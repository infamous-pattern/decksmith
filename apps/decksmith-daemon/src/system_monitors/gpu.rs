//! GPU telemetry is queried only for cards selected on active monitor keys.
use super::percent;
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    io::Read,
    os::fd::AsRawFd,
    path::Path,
    process::{Command, Stdio},
    thread,
    time::{Duration, Instant},
};

const QUERY_TIMEOUT: Duration = Duration::from_millis(1500);

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub(crate) enum GpuMetric {
    Usage,
    Vram,
}

#[derive(Debug, Default, PartialEq, Eq)]
pub(super) struct GpuReadings {
    pub usage: Option<u8>,
    pub vram: Option<u8>,
}

pub(super) fn valid_pci_address(address: &str) -> bool {
    address.len() == 12
        && address
            .bytes()
            .zip(b"dddd:bb:ss.f")
            .all(|(byte, part)| match part {
                b':' | b'.' => byte == *part,
                b'f' => matches!(byte, b'0'..=b'7'),
                _ => matches!(byte, b'0'..=b'9' | b'a'..=b'f'),
            })
}

pub(super) fn collect(addresses: BTreeSet<&str>) -> BTreeMap<String, GpuReadings> {
    // Run vendor queries concurrently so a slow card cannot prevent other GPUs
    // from being sampled. Usage and memory share one query per active card.
    thread::scope(|scope| {
        let mut readings = BTreeMap::new();
        let mut queries = Vec::new();
        for address in addresses {
            if !valid_pci_address(address) {
                continue;
            }
            let device = Path::new("/sys/bus/pci/devices").join(address);
            let Ok(driver) = fs::read_link(device.join("driver")) else {
                continue;
            };
            let Ok(power) = fs::read_to_string(device.join("power/runtime_status")) else {
                continue;
            };
            if !matches!(power.trim(), "active" | "unsupported") {
                continue;
            }
            match driver.file_name().and_then(|name| name.to_str()) {
                Some("amdgpu") => {
                    readings.insert(address.to_owned(), amd_readings(&device));
                }
                Some(driver @ ("nvidia" | "i915" | "xe")) => {
                    let tool = if driver == "nvidia" {
                        "nvidia-smi"
                    } else {
                        "xpu-smi"
                    };
                    let Some(executable) = ["/usr/bin", "/usr/local/bin"]
                        .into_iter()
                        .map(|directory| Path::new(directory).join(tool))
                        .find(|path| path.is_file())
                    else {
                        continue;
                    };
                    if let Ok(query) = thread::Builder::new()
                        .name("decksmith-gpu-query".into())
                        .spawn_scoped(scope, move || query_vendor(&executable, address))
                    {
                        queries.push((address, query));
                    }
                }
                _ => {}
            }
        }
        for (address, query) in queries {
            if let Ok(Some(values)) = query.join() {
                readings.insert(address.to_owned(), values);
            }
        }
        readings
    })
}

fn amd_readings(device: &Path) -> GpuReadings {
    let read = |name| {
        fs::read_to_string(device.join(name))
            .ok()?
            .trim()
            .parse::<u64>()
            .ok()
    };
    let vram = || percent(read("mem_info_vram_used")?, read("mem_info_vram_total")?);
    GpuReadings {
        usage: read("gpu_busy_percent").and_then(|used| percent(used, 100)),
        vram: vram(),
    }
}

fn query_vendor(executable: &Path, address: &str) -> Option<GpuReadings> {
    let mut child = Command::new(executable)
        .args([
            "--id",
            address,
            "--query-gpu=pci.bus_id,utilization.gpu,memory.used,memory.free",
            "--format=csv,noheader,nounits",
        ])
        .env("LC_ALL", "C")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    let deadline = Instant::now() + QUERY_TIMEOUT;
    loop {
        match child.try_wait() {
            Ok(Some(status)) if status.success() => {
                let stdout = child.stdout.take()?;
                // Never wait on a pipe inherited by a descendant of the tool.
                let fd = stdout.as_raw_fd();
                let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
                if flags < 0
                    || unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } < 0
                {
                    return None;
                }
                let mut data = String::new();
                stdout.take(1025).read_to_string(&mut data).ok()?;
                return (data.len() <= 1024)
                    .then(|| parse_vendor_row(address, &data))
                    .flatten();
            }
            Ok(Some(_)) => return None,
            Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(10)),
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
        }
    }
}

fn parse_vendor_row(address: &str, output: &str) -> Option<GpuReadings> {
    let mut lines = output.trim().lines();
    let [bus_id, usage, used, free] = lines
        .next()?
        .split(',')
        .map(str::trim)
        .collect::<Vec<_>>()
        .try_into()
        .ok()?;
    // NVIDIA may return an eight-digit PCI domain, while sysfs uses four.
    let bus_id = if bus_id.len() == 16 {
        bus_id.strip_prefix("0000")?
    } else {
        bus_id
    };
    if lines.next().is_some() || !bus_id.eq_ignore_ascii_case(address) {
        return None;
    }
    let nonnegative = |field: &str| {
        field
            .parse::<f64>()
            .ok()
            .filter(|n| n.is_finite() && *n >= 0.0)
    };
    let usage = nonnegative(usage)
        .filter(|n| *n <= 100.0)
        .map(|n| n.round() as u8);
    let vram = || {
        let used = nonnegative(used)?;
        let total = used + nonnegative(free)?;
        (total.is_finite() && total > 0.0).then(|| (used / total * 100.0).round() as u8)
    };
    Some(GpuReadings {
        usage,
        vram: vram(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn vendor_readings_only_use_the_requested_device_and_keep_missing_metrics_independent() {
        let nvidia = parse_vendor_row("0000:4a:00.0", "00000000:4A:00.0, 30, 24, 76\n");
        assert_eq!(
            nvidia,
            Some(GpuReadings {
                usage: Some(30),
                vram: Some(24)
            })
        );
        let intel = parse_vendor_row("0000:4a:00.0", "0000:4a:00.0, N/A, 123.2, 369.6\n");
        assert_eq!(
            intel,
            Some(GpuReadings {
                usage: None,
                vram: Some(25)
            })
        );
        let unsupported = parse_vendor_row("0000:4a:00.0", "0000:4a:00.0, 0, N/A, N/A");
        assert_eq!(
            unsupported,
            Some(GpuReadings {
                usage: Some(0),
                vram: None
            })
        );
        assert_eq!(
            parse_vendor_row("0000:4a:00.0", "0000:47:00.0, 10, 1, 2"),
            None
        );
        assert_eq!(
            parse_vendor_row(
                "0000:4a:00.0",
                "0000:4a:00.0, 10, 1, 2\n0000:4a:00.0, 20, 1, 2"
            ),
            None
        );
    }
}
