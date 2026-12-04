//! Local, read-only samples shared by the saved-profile renderer and Studio.
mod gpu;

use crate::plugin_binding::Binding;
use gpu::{GpuMetric, GpuReadings, valid_pci_address};
use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    ffi::CString,
    fs,
    sync::{Arc, Condvar, Mutex},
    thread::JoinHandle,
    time::{Duration, Instant},
};

pub(crate) const PROVIDER: &str = "com.infamous-pattern.system-monitor";
const INTERVAL: Duration = Duration::from_secs(2);
const GPU_INTERVAL: Duration = Duration::from_secs(5);
const MAX_AGE: Duration = Duration::from_secs(6);
pub(crate) const HISTORY_SAMPLES: usize = 30;

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub(crate) enum Display {
    #[default]
    Number,
    Line,
    Histogram,
}

impl Display {
    pub fn from_binding(binding: &Binding) -> Option<Self> {
        match binding.settings.as_object()?.get("display") {
            None => Some(Self::Number),
            Some(value) => match value.as_str()? {
                "number" => Some(Self::Number),
                "line" => Some(Self::Line),
                "histogram" => Some(Self::Histogram),
                _ => None,
            },
        }
    }
}

#[derive(Clone, Copy, Default)]
pub(crate) struct Appearance {
    pub color: Option<crate::pages::LabelColor>,
    pub bold: bool,
}

impl Appearance {
    pub fn from_binding(binding: &Binding) -> Option<Self> {
        use crate::pages::LabelColor;
        let settings = binding.settings.as_object()?;
        let color = match settings.get("color") {
            None => None,
            Some(value) => match value.as_str()? {
                "default" => None,
                "white" => Some(LabelColor::White),
                "red" => Some(LabelColor::Red),
                "orange" => Some(LabelColor::Orange),
                "yellow" => Some(LabelColor::Yellow),
                "green" => Some(LabelColor::Green),
                "blue" => Some(LabelColor::Blue),
                _ => return None,
            },
        };
        let bold = match settings.get("bold") {
            None => false,
            Some(value) => value.as_bool()?,
        };
        Some(Self { color, bold })
    }
}

#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub(crate) enum Target {
    Cpu,
    Memory,
    Storage(String),
    Network(String),
    Gpu(String, GpuMetric),
}

impl Target {
    pub fn from_binding(binding: &Binding) -> Option<Self> {
        if binding.provider != PROVIDER || binding.schema != 1 {
            return None;
        }
        let settings = binding.settings.as_object()?;
        Display::from_binding(binding)?;
        Appearance::from_binding(binding)?;
        let source_fields = settings
            .keys()
            .filter(|key| !matches!(key.as_str(), "display" | "color" | "bold"))
            .count();
        match binding.action.as_str() {
            "cpu" if source_fields == 0 => Some(Self::Cpu),
            "memory" if source_fields == 0 => Some(Self::Memory),
            "storage" if source_fields == 1 => {
                let path = settings.get("source")?.as_str()?;
                (path.starts_with('/') && path.len() <= 1024 && !path.chars().any(char::is_control))
                    .then(|| Self::Storage(path.into()))
            }
            "network" if source_fields == 1 => {
                let name = settings.get("source")?.as_str()?;
                (!name.is_empty()
                    && name.len() < libc::IFNAMSIZ
                    && !matches!(name, "." | "..")
                    && name
                        .bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b"_.-".contains(&b)))
                .then(|| Self::Network(name.into()))
            }
            "gpu" | "vram" if source_fields == 1 => {
                let address = settings.get("source")?.as_str()?;
                let metric = if binding.action == "gpu" {
                    GpuMetric::Usage
                } else {
                    GpuMetric::Vram
                };
                valid_pci_address(address).then(|| Self::Gpu(address.into(), metric))
            }
            _ => None,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) enum Reading {
    Pending,
    Unavailable,
    Stale,
    Percent(u8),
    // Thousandths of a byte per second preserve the distinction between
    // idle and the smallest nonzero rate at our sampling interval.
    Network { receive: u64, transmit: u64 },
}

impl Reading {
    pub fn chart_sample(&self) -> Option<[u64; 2]> {
        match *self {
            Self::Percent(n) => Some([u64::from(n), 0]),
            Self::Network { receive, transmit } => Some([receive, transmit]),
            _ => None,
        }
    }

    pub fn chart_ceiling(&self, history: &[[u64; 2]]) -> u64 {
        if matches!(self, Self::Network { .. }) {
            history
                .iter()
                .flatten()
                .copied()
                .max()
                .unwrap_or(0)
                .max(1000)
        } else {
            100
        }
    }

    pub fn captions(&self, target: Option<&Target>) -> [String; 2] {
        match self {
            Self::Network { receive, transmit } => [
                format!("↓ {}", format_rate(*receive)),
                format!("↑ {}", format_rate(*transmit)),
            ],
            Self::Percent(value) => {
                let metric = match target {
                    Some(Target::Cpu) => "CPU: ",
                    Some(Target::Memory) => "RAM: ",
                    Some(Target::Storage(_)) => "Disk: ",
                    Some(Target::Gpu(_, GpuMetric::Usage)) => "GPU: ",
                    Some(Target::Gpu(_, GpuMetric::Vram)) => "VRAM: ",
                    _ => "",
                };
                [format!("{metric}{value}%"), String::new()]
            }
            Self::Pending => ["Waiting".into(), String::new()],
            Self::Unavailable => ["Unavailable".into(), String::new()],
            Self::Stale => ["Stale".into(), String::new()],
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) struct Observation {
    pub reading: Reading,
    pub history: Option<Arc<[[u64; 2]]>>,
}

impl From<Reading> for Observation {
    fn from(reading: Reading) -> Self {
        Self {
            reading,
            history: None,
        }
    }
}

// The flag requests history for a chart using this target. Numeric keys can
// share that target but receive only its current reading.
pub(crate) type Subscriptions = BTreeMap<Target, bool>;
pub(crate) type Readings = BTreeMap<Target, Observation>;
pub(crate) type DeviceSubscriptions =
    BTreeMap<decksmith_core::device_context::DeviceId, (u64, Subscriptions)>;

// A replaced device must not revive its old samples. A continuously subscribed
// peer can still share its fresh reading and chart history with the new owner.
pub(crate) fn monitor_targets(
    previous: &DeviceSubscriptions,
    active: &DeviceSubscriptions,
) -> (Subscriptions, BTreeSet<Target>) {
    let mut targets = Subscriptions::new();
    let mut continuing = BTreeSet::new();
    for (id, (connection, subscriptions)) in active {
        let old = previous.get(id).filter(|(owner, _)| owner == connection);
        for (target, chart) in subscriptions {
            *targets.entry(target.clone()).or_default() |= chart;
            if old.is_some_and(|(_, old)| old.contains_key(target)) {
                continuing.insert(target.clone());
            }
        }
    }
    let reset = targets
        .keys()
        .filter(|target| !continuing.contains(*target))
        .cloned()
        .collect();
    (targets, reset)
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct Subscription {
    since: u64,
    chart_since: Option<u64>,
}

type Active = BTreeMap<Target, Subscription>;

#[derive(Default)]
struct State {
    active: Active,
    revision: u64,
    latest: BTreeMap<Target, (Instant, Observation)>,
    changed: bool,
    stop: bool,
}

#[derive(Default)]
pub(crate) struct Observer {
    system: Lane,
    gpu: Lane,
}

impl Observer {
    pub fn configure(&mut self, targets: Subscriptions, reset: &BTreeSet<Target>, restart: bool) {
        let (gpu, system) = targets
            .into_iter()
            .partition(|(target, _)| matches!(target, Target::Gpu(..)));
        self.system
            .configure(system, reset, restart, INTERVAL, Sample::collect_system);
        self.gpu
            .configure(gpu, reset, restart, GPU_INTERVAL, Sample::collect_gpu);
    }

    pub fn snapshot(&mut self, force: bool) -> Option<Readings> {
        let now = Instant::now();
        let system_changed = self.system.refresh(now);
        let gpu_changed = self.gpu.refresh(now);
        (force || system_changed || gpu_changed).then(|| {
            self.system
                .readings
                .iter()
                .chain(&self.gpu.readings)
                .map(|(target, reading)| (target.clone(), reading.clone()))
                .collect()
        })
    }
}

#[derive(Default)]
struct Lane {
    worker: Option<Result<Worker, std::io::Error>>,
    readings: Readings,
    expires: Option<Instant>,
}

impl Lane {
    fn configure(
        &mut self,
        targets: Subscriptions,
        reset: &BTreeSet<Target>,
        restart: bool,
        interval: Duration,
        collect: fn(&Active) -> Sample,
    ) {
        // Park workers after use, and do not create one for an unused lane.
        if targets.is_empty() && self.worker.is_none() {
            return;
        }
        let worker = self.worker.get_or_insert_with(|| {
            Worker::start(interval, collect).inspect_err(|error| {
                tracing::warn!(%error, "System monitor worker unavailable");
            })
        });
        match worker {
            Ok(worker) => worker.configure(targets, reset, restart),
            Err(_) => {
                self.readings = targets
                    .into_keys()
                    .map(|target| (target, Reading::Unavailable.into()))
                    .collect();
            }
        }
    }

    fn refresh(&mut self, now: Instant) -> bool {
        let Some(Ok(worker)) = &self.worker else {
            return false;
        };
        let mut state = worker.shared.0.lock().unwrap();
        if !state.changed && self.expires.is_none_or(|expires| now < expires) {
            return false;
        }
        state.changed = false;
        self.expires = None;
        self.readings = state
            .active
            .keys()
            .map(|target| {
                let reading = match state.latest.get(target) {
                    Some((at, reading)) if now < *at + worker.max_age => {
                        let expires = *at + worker.max_age;
                        self.expires = Some(self.expires.map_or(expires, |old| old.min(expires)));
                        reading.clone()
                    }
                    Some(_) => Reading::Stale.into(),
                    None => Reading::Pending.into(),
                };
                (target.clone(), reading)
            })
            .collect();
        true
    }
}

struct Worker {
    shared: Arc<(Mutex<State>, Condvar)>,
    thread: Option<JoinHandle<()>>,
    max_age: Duration,
}

impl Worker {
    fn start(
        interval: Duration,
        collect: impl Fn(&Active) -> Sample + Send + 'static,
    ) -> std::io::Result<Self> {
        let shared = Arc::new((Mutex::new(State::default()), Condvar::new()));
        let worker = shared.clone();
        let max_age = interval * 3;
        let thread = std::thread::Builder::new()
            .name(if interval == GPU_INTERVAL {
                "decksmith-gpu-monitors".into()
            } else {
                "decksmith-system-monitors".into()
            })
            .spawn(move || run(&worker, interval, max_age, collect))?;
        Ok(Self {
            shared,
            thread: Some(thread),
            max_age,
        })
    }

    fn configure(&self, targets: Subscriptions, reset: &BTreeSet<Target>, restart: bool) {
        let (lock, wake) = &*self.shared;
        let mut state = lock.lock().unwrap();
        let revision = state.revision.wrapping_add(1);
        let active: Active = targets
            .into_iter()
            .map(|(target, chart)| {
                let previous = state
                    .active
                    .get(&target)
                    .filter(|_| !restart && !reset.contains(&target));
                let subscription = Subscription {
                    since: previous.map_or(revision, |old| old.since),
                    chart_since: chart
                        .then(|| previous.and_then(|old| old.chart_since).unwrap_or(revision)),
                };
                (target, subscription)
            })
            .collect();
        if state.active == active {
            return;
        }
        // Drop departed readings immediately. A chart mode change does not
        // invalidate a numeric sample, but it starts/ends that chart series.
        let State {
            active: previous,
            latest,
            ..
        } = &mut *state;
        latest.retain(|target, (_, value)| {
            let Some((new, old)) = active.get(target).zip(previous.get(target)) else {
                return false;
            };
            if new.chart_since != old.chart_since {
                value.history = None;
            }
            new.since == old.since
        });
        *previous = active;
        state.revision = revision;
        state.changed = true;
        wake.notify_one();
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        let (lock, wake) = &*self.shared;
        lock.lock().unwrap().stop = true;
        wake.notify_one();
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

fn run(
    shared: &(Mutex<State>, Condvar),
    interval: Duration,
    max_age: Duration,
    collect: impl Fn(&Active) -> Sample,
) {
    let (lock, wake) = shared;
    let mut state = lock.lock().unwrap();
    let mut previous: Option<(Instant, Active, Sample)> = None;
    let mut history = BTreeMap::new();
    loop {
        while state.active.is_empty() && !state.stop {
            previous = None;
            history.clear();
            state = wake.wait(state).unwrap();
        }
        if state.stop {
            return;
        }
        let active = state.active.clone();
        let revision = state.revision;
        drop(state);
        let at = Instant::now();
        let sample = collect(&active);
        if previous
            .as_ref()
            .is_none_or(|(before, _, _)| at.duration_since(*before) >= max_age)
        {
            previous = None;
            history.clear();
        }
        history.retain(|target, (since, _)| {
            active
                .get(target)
                .and_then(|subscription| subscription.chart_since)
                == Some(*since)
        });
        state = lock.lock().unwrap();
        if state.stop {
            return;
        }
        for (target, subscription) in &active {
            // A slow sample may finish after a page change or device fence.
            // Publish only for subscriptions that survived collection.
            if state.active.get(target) != Some(subscription) {
                continue;
            }
            let prior = previous.as_ref().and_then(|(before, old, sample)| {
                let old = old.get(target)?;
                (old.since == subscription.since).then_some((at.duration_since(*before), sample))
            });
            let reading = sample.reading(target, prior);
            let history = subscription.chart_since.and_then(|since| {
                let (_, samples) = history
                    .entry(target.clone())
                    .or_insert_with(|| (since, VecDeque::new()));
                update_history(samples, &reading)
            });
            state
                .latest
                .insert(target.clone(), (at, Observation { reading, history }));
            state.changed = true;
        }
        previous = Some((at, active, sample));
        (state, _) = wake
            .wait_timeout_while(state, interval.saturating_sub(at.elapsed()), |s| {
                s.revision == revision && !s.stop
            })
            .unwrap();
    }
}

fn update_history(samples: &mut VecDeque<[u64; 2]>, reading: &Reading) -> Option<Arc<[[u64; 2]]>> {
    let Some(sample) = reading.chart_sample() else {
        samples.clear();
        return None;
    };
    if samples.len() == HISTORY_SAMPLES {
        samples.pop_front();
    }
    samples.push_back(sample);
    Some(Arc::from(&*samples.make_contiguous()))
}

#[derive(Debug, Clone, Copy)]
struct Cpu {
    total: u64,
    idle: u64,
}

fn cpu(stat: &str) -> Option<Cpu> {
    let mut fields = stat.lines().next()?.split_whitespace();
    if fields.next()? != "cpu" {
        return None;
    }
    let values: [u64; 8] = fields
        .take(8)
        .map(str::parse)
        .collect::<Result<Vec<_>, _>>()
        .ok()?
        .try_into()
        .ok()?;
    Some(Cpu {
        total: values.into_iter().try_fold(0u64, u64::checked_add)?,
        idle: values[3].checked_add(values[4])?,
    })
}

fn percent(used: u64, total: u64) -> Option<u8> {
    (total > 0 && used <= total)
        .then(|| ((u128::from(used) * 100 + u128::from(total / 2)) / u128::from(total)) as u8)
}

fn memory(info: &str) -> Option<u8> {
    let field = |name| {
        let mut fields = info
            .lines()
            .find_map(|line| line.strip_prefix(name))?
            .split_whitespace();
        let value = fields.next()?.parse::<u64>().ok()?;
        (fields.next() == Some("kB")).then_some(value)
    };
    let total = field("MemTotal:")?;
    percent(total.checked_sub(field("MemAvailable:")?)?, total)
}

fn mount_path(field: &str) -> String {
    let mut path = String::new();
    let mut rest = field;
    while let Some((prefix, escape)) = rest.split_once('\\') {
        path.push_str(prefix);
        if let Some((_, character)) = [("040", ' '), ("011", '\t'), ("012", '\n'), ("134", '\\')]
            .into_iter()
            .find(|(code, _)| escape.starts_with(code))
        {
            path.push(character);
            rest = &escape[3..];
        } else {
            path.push('\\');
            rest = escape;
        }
    }
    path.push_str(rest);
    path
}

fn local_mounts(mountinfo: &str) -> BTreeSet<String> {
    let mut mounts = BTreeMap::new();
    for (path, kind) in mountinfo.lines().filter_map(|line| {
        let (fields, filesystem) = line.split_once(" - ")?;
        Some((
            mount_path(fields.split_whitespace().nth(4)?),
            filesystem.split_whitespace().next()?,
        ))
    }) {
        let local = matches!(
            kind,
            "btrfs" | "ext2" | "ext3" | "ext4" | "f2fs" | "overlay" | "tmpfs" | "xfs" | "zfs"
        );
        // An overmount may hide the original source. Skip ambiguous paths.
        mounts
            .entry(path)
            .and_modify(|supported| *supported = false)
            .or_insert(local);
    }
    mounts
        .into_iter()
        .filter_map(|(path, supported)| supported.then_some(path))
        .collect()
}

fn storage(path: &str) -> Option<u8> {
    let path = CString::new(path).ok()?;
    let mut stat = std::mem::MaybeUninit::<libc::statvfs>::uninit();
    // The C string is terminated and statvfs initializes the output on success.
    if unsafe { libc::statvfs(path.as_ptr(), stat.as_mut_ptr()) } != 0 {
        return None;
    }
    let stat = unsafe { stat.assume_init() };
    percent(stat.f_blocks.checked_sub(stat.f_bfree)?, stat.f_blocks)
}

#[derive(Debug, Clone, Copy)]
struct Network {
    index: u32,
    receive: u64,
    transmit: u64,
}

fn network_counters(text: &str, name: &str, index: u32) -> Option<Network> {
    let (_, counters) = text
        .lines()
        .filter_map(|line| line.split_once(':'))
        .find(|(interface, _)| interface.trim() == name)?;
    let mut fields = counters.split_whitespace();
    Some(Network {
        index,
        receive: fields.next()?.parse().ok()?,
        transmit: fields.nth(7)?.parse().ok()?,
    })
}

fn network(text: &str, name: &str) -> Option<Network> {
    let base = std::path::Path::new("/sys/class/net").join(name);
    let status = fs::read_to_string(base.join("operstate")).ok()?;
    if !matches!(status.trim(), "up" | "unknown") {
        return None;
    }
    let index = fs::read_to_string(base.join("ifindex"))
        .ok()?
        .trim()
        .parse()
        .ok()?;
    network_counters(text, name, index)
}

fn rate(bytes: u64, elapsed: Duration) -> u64 {
    ((bytes as f64 / elapsed.as_secs_f64()) * 1000.).round() as u64
}

pub(crate) fn format_rate(millibytes_per_second: u64) -> String {
    let per_second = millibytes_per_second as f64 / 1000.;
    if millibytes_per_second != 0 && per_second < 1. {
        return "<1 B/s".into();
    }
    for (divisor, units) in [
        (1_073_741_824., "GiB/s"),
        (1_048_576., "MiB/s"),
        (1024., "KiB/s"),
    ] {
        if per_second >= divisor {
            return format!("{:.1} {units}", per_second / divisor);
        }
    }
    format!("{per_second:.0} B/s")
}

#[derive(Default)]
struct Sample {
    cpu: Option<Cpu>,
    memory: Option<u8>,
    storage: BTreeMap<String, u8>,
    network: BTreeMap<String, Network>,
    gpu: BTreeMap<String, GpuReadings>,
}

impl Sample {
    fn collect_system(targets: &Active) -> Self {
        let cpu = targets
            .contains_key(&Target::Cpu)
            .then(|| {
                fs::read_to_string("/proc/stat")
                    .ok()
                    .and_then(|data| cpu(&data))
            })
            .flatten();
        let memory = targets
            .contains_key(&Target::Memory)
            .then(|| {
                fs::read_to_string("/proc/meminfo")
                    .ok()
                    .and_then(|data| memory(&data))
            })
            .flatten();
        let mounts = if targets
            .keys()
            .any(|target| matches!(target, Target::Storage(_)))
        {
            fs::read_to_string("/proc/self/mountinfo")
                .ok()
                .map(|data| local_mounts(&data))
                .unwrap_or_default()
        } else {
            BTreeSet::new()
        };
        let network_text = if targets
            .keys()
            .any(|target| matches!(target, Target::Network(_)))
        {
            fs::read_to_string("/proc/net/dev").unwrap_or_default()
        } else {
            String::new()
        };
        let mut sample = Self {
            cpu,
            memory,
            storage: BTreeMap::new(),
            network: BTreeMap::new(),
            ..Self::default()
        };
        for target in targets.keys() {
            match target {
                Target::Storage(path) if mounts.contains(path) => {
                    if let Some(value) = storage(path) {
                        sample.storage.insert(path.clone(), value);
                    }
                }
                Target::Network(name) => {
                    if let Some(value) = network(&network_text, name) {
                        sample.network.insert(name.clone(), value);
                    }
                }
                _ => {}
            }
        }
        sample
    }

    fn collect_gpu(targets: &Active) -> Self {
        Self {
            gpu: gpu::collect(
                targets
                    .keys()
                    .filter_map(|target| match target {
                        Target::Gpu(address, _) => Some(address.as_str()),
                        _ => None,
                    })
                    .collect(),
            ),
            ..Self::default()
        }
    }

    fn reading(&self, target: &Target, previous: Option<(Duration, &Self)>) -> Reading {
        let previous = previous.filter(|(elapsed, _)| !elapsed.is_zero() && *elapsed <= MAX_AGE);
        let value = match target {
            Target::Cpu => self.cpu.map(|current| {
                let value = previous.and_then(|(_, sample)| {
                    let old = sample.cpu?;
                    let total = current.total.checked_sub(old.total)?;
                    let idle = current.idle.checked_sub(old.idle)?;
                    percent(total.checked_sub(idle)?, total)
                });
                value.map_or(Reading::Pending, Reading::Percent)
            }),
            Target::Memory => self.memory.map(Reading::Percent),
            Target::Gpu(address, metric) => self
                .gpu
                .get(address)
                .and_then(|reading| match metric {
                    GpuMetric::Usage => reading.usage,
                    GpuMetric::Vram => reading.vram,
                })
                .map(Reading::Percent),
            Target::Storage(path) => self.storage.get(path).copied().map(Reading::Percent),
            Target::Network(name) => self.network.get(name).map(|current| {
                previous
                    .and_then(|(elapsed, sample)| {
                        let old = sample.network.get(name)?;
                        if old.index != current.index {
                            return None;
                        }
                        let receive = current.receive.checked_sub(old.receive)?;
                        let transmit = current.transmit.checked_sub(old.transmit)?;
                        Some(Reading::Network {
                            receive: rate(receive, elapsed),
                            transmit: rate(transmit, elapsed),
                        })
                    })
                    .unwrap_or(Reading::Pending)
            }),
        };
        value.unwrap_or(Reading::Unavailable)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::sync::{
        atomic::{AtomicU64, Ordering},
        mpsc,
    };

    fn wait_for_readings(observer: &mut Observer, ready: impl Fn(&Readings) -> bool) -> Readings {
        let deadline = Instant::now() + Duration::from_secs(2);
        loop {
            let readings = observer.snapshot(true).unwrap();
            if ready(&readings) {
                return readings;
            }
            assert!(Instant::now() < deadline, "Latest readings: {readings:?}");
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    #[test]
    fn stalled_gpu_cannot_delay_system_samples_or_publish_after_a_fence() {
        let gpu = Target::Gpu("0000:47:00.0".into(), GpuMetric::Usage);
        let (started, sampling) = mpsc::channel();
        let (finish, release) = mpsc::channel();
        let mut observer = Observer::default();
        let interval = Duration::from_millis(50);
        let sample_number = AtomicU64::new(0);
        observer.system.worker = Some(Worker::start(interval, move |_| {
            let count = sample_number.fetch_add(1, Ordering::Relaxed) + 1;
            Sample {
                cpu: Some(Cpu {
                    total: count * 10,
                    idle: count * 3,
                }),
                memory: Some(55),
                ..Sample::default()
            }
        }));
        observer.gpu.worker = Some(Worker::start(GPU_INTERVAL, move |_| {
            started.send(()).unwrap();
            let _ = release.recv_timeout(Duration::from_secs(3));
            Sample {
                gpu: BTreeMap::from([(
                    "0000:47:00.0".into(),
                    GpuReadings {
                        usage: Some(99),
                        vram: None,
                    },
                )]),
                ..Sample::default()
            }
        }));
        let mut subscriptions = Subscriptions::from([
            (Target::Cpu, true),
            (Target::Memory, true),
            (gpu.clone(), true),
        ]);
        observer.configure(subscriptions.clone(), &BTreeSet::new(), false);
        sampling.recv_timeout(Duration::from_secs(2)).unwrap();
        let fresh = wait_for_readings(&mut observer, |readings| {
            readings
                .get(&Target::Cpu)
                .is_some_and(|value| value.reading == Reading::Percent(70))
                && readings.get(&Target::Memory).is_some_and(|value| {
                    value
                        .history
                        .as_ref()
                        .is_some_and(|history| history.len() >= 2)
                })
        });
        assert_eq!(fresh[&gpu].reading, Reading::Pending);
        subscriptions.remove(&gpu);
        observer.configure(subscriptions.clone(), &BTreeSet::new(), true);
        let fenced = observer.snapshot(true).unwrap();
        assert!(!fenced.contains_key(&gpu));
        assert!(fenced[&Target::Cpu].history.is_none());
        finish.send(()).unwrap();
        let resumed = wait_for_readings(&mut observer, |readings| {
            readings[&Target::Cpu].reading == Reading::Percent(70)
        });
        assert!(!resumed.contains_key(&gpu));
        let gpu = observer.gpu.worker.as_ref().unwrap().as_ref().unwrap();
        assert!(gpu.shared.0.lock().unwrap().latest.is_empty());
    }

    #[test]
    fn history_survives_other_targets_but_not_unsubscribe_or_chart_restart() {
        let mut observer = Observer::default();
        observer.system.worker = Some(Worker::start(Duration::from_millis(50), |_| Sample {
            memory: Some(55),
            ..Sample::default()
        }));
        let memory = Subscriptions::from([(Target::Memory, true)]);
        observer.configure(memory.clone(), &BTreeSet::new(), false);
        let has_history = |readings: &Readings| {
            readings[&Target::Memory]
                .history
                .as_ref()
                .is_some_and(|history| history.len() >= 2)
        };
        let initial = wait_for_readings(&mut observer, has_history);
        let mut combined = memory.clone();
        combined.insert(Target::Storage("/".into()), false);
        observer.configure(combined, &BTreeSet::new(), false);
        let added = observer.snapshot(true).unwrap();
        assert!(
            added[&Target::Memory].history.as_ref().unwrap().len()
                >= initial[&Target::Memory].history.as_ref().unwrap().len()
        );
        observer.configure(
            Subscriptions::from([(Target::Memory, false)]),
            &BTreeSet::new(),
            false,
        );
        assert!(
            observer.snapshot(true).unwrap()[&Target::Memory]
                .history
                .is_none()
        );
        observer.configure(memory.clone(), &BTreeSet::new(), false);
        let chart = observer.snapshot(true).unwrap();
        assert!(
            chart[&Target::Memory]
                .history
                .as_ref()
                .is_none_or(|history| history.len() == 1)
        );
        observer.configure(Subscriptions::new(), &BTreeSet::new(), false);
        assert!(observer.snapshot(true).unwrap().is_empty());
        observer.configure(memory, &BTreeSet::new(), false);
        let returned = observer.snapshot(true).unwrap();
        assert!(
            returned[&Target::Memory]
                .history
                .as_ref()
                .is_none_or(|history| history.len() == 1)
        );
    }

    #[test]
    fn replacement_discards_its_series_and_keeps_a_continuous_peers_series() {
        use decksmith_core::device_context::DeviceId;
        let a = DeviceId::from_bytes([1; 16]).unwrap();
        let b = DeviceId::from_bytes([2; 16]).unwrap();
        let cpu = Subscriptions::from([(Target::Cpu, true)]);
        let memory = Subscriptions::from([(Target::Memory, true)]);
        let previous = DeviceSubscriptions::from([
            (
                a,
                (
                    1,
                    Subscriptions::from([(Target::Cpu, true), (Target::Memory, true)]),
                ),
            ),
            (b, (1, memory.clone())),
        ]);
        let next = DeviceSubscriptions::from([(a, (2, cpu.clone())), (b, (1, memory))]);
        let (_, reset) = monitor_targets(&previous, &next);
        assert_eq!(reset, BTreeSet::from([Target::Cpu]));
    }

    #[test]
    fn gpu_preserves_pci_selection_and_names_both_percentages() {
        let address = "0000:47:00.0";
        let mut binding = Binding {
            provider: PROVIDER.into(),
            action: "gpu".into(),
            schema: 1,
            settings: json!({"source": address, "display": "line"}),
        };
        let target = Target::from_binding(&binding).unwrap();
        assert_eq!(target, Target::Gpu(address.into(), GpuMetric::Usage));
        assert_eq!(
            Reading::Percent(17).captions(Some(&target)),
            ["GPU: 17%", ""]
        );
        binding.action = "vram".into();
        assert_eq!(
            Reading::Percent(25).captions(Target::from_binding(&binding).as_ref()),
            ["VRAM: 25%", ""]
        );
        binding.settings["source"] = json!("../driver");
        assert_eq!(Target::from_binding(&binding), None);
    }

    #[test]
    fn valid_sources_are_read_only_and_invalid_sources_do_not_subscribe() {
        let mut binding = Binding {
            provider: PROVIDER.into(),
            action: "network".into(),
            schema: 1,
            settings: json!({"source": "lo"}),
        };
        assert_eq!(
            Target::from_binding(&binding),
            Some(Target::Network("lo".into()))
        );
        assert!(!binding.supported(false));
        for invalid in ["../eth0", "..", "", "interface-name-that-is-too-long"] {
            binding.settings["source"] = json!(invalid);
            assert_eq!(Target::from_binding(&binding), None);
        }
        let mounts = local_mounts(
            "1 0 0:1 / / rw - ext4 /dev/root rw\n\
             2 1 0:2 / /mount\\040space rw - btrfs /dev/root rw\n\
             3 1 0:3 / /remote rw - nfs host:/ rw\n\
             4 1 0:4 / /stacked rw - ext4 /dev/root rw\n\
             5 4 0:5 / /stacked rw - nfs host:/ rw",
        );
        assert_eq!(mounts, BTreeSet::from(["/".into(), "/mount space".into()]));
        assert_eq!(mount_path(r"/mount\134040"), r"/mount\040");
        assert_eq!(
            memory("MemTotal: 1000 kB\nMemAvailable: 750 kB\n"),
            Some(25)
        );
        assert_eq!(memory("MemTotal: 1000 kB\nMemFree: 750 kB\n"), None);
    }

    #[test]
    fn percentage_readings_name_the_metric_and_style_does_not_change_its_source() {
        let reading = Reading::Percent(21);
        for (target, caption) in [
            (Target::Cpu, "CPU: 21%"),
            (Target::Memory, "RAM: 21%"),
            (Target::Storage("/".into()), "Disk: 21%"),
        ] {
            assert_eq!(reading.captions(Some(&target)), [caption, ""]);
        }
        assert_eq!(
            Reading::Unavailable.captions(Some(&Target::Cpu)),
            ["Unavailable", ""]
        );
        let mut binding = Binding {
            provider: PROVIDER.into(),
            action: "storage".into(),
            schema: 1,
            settings: json!({"source": "/", "display": "line", "color": "red", "bold": true}),
        };
        let appearance = Appearance::from_binding(&binding).unwrap();
        assert_eq!(appearance.color.unwrap().rgb(), [255, 70, 70]);
        assert!(appearance.bold);
        assert_eq!(
            Target::from_binding(&binding),
            Some(Target::Storage("/".into()))
        );
        binding.settings["bold"] = json!(1);
        assert_eq!(Target::from_binding(&binding), None);
    }

    #[test]
    fn chart_preferences_share_the_same_sampler_target() {
        let mut binding = Binding {
            provider: PROVIDER.into(),
            action: "storage".into(),
            schema: 1,
            settings: json!({"source": "/"}),
        };
        for (value, display) in [
            (None, Display::Number),
            (Some("line"), Display::Line),
            (Some("histogram"), Display::Histogram),
        ] {
            if let Some(value) = value {
                binding.settings["display"] = json!(value);
            }
            assert_eq!(Display::from_binding(&binding), Some(display));
            assert_eq!(
                Target::from_binding(&binding),
                Some(Target::Storage("/".into()))
            );
        }
        binding.settings["display"] = json!("unrecognized");
        assert_eq!(Target::from_binding(&binding), None);
    }

    #[test]
    fn chart_history_is_bounded_and_a_missing_reading_breaks_the_series() {
        let mut history = VecDeque::new();
        for value in 0..=HISTORY_SAMPLES {
            update_history(&mut history, &Reading::Percent(value as u8));
        }
        assert_eq!(history.len(), HISTORY_SAMPLES);
        assert_eq!(history.front(), Some(&[1, 0]));
        assert_eq!(history.back(), Some(&[HISTORY_SAMPLES as u64, 0]));
        assert!(update_history(&mut history, &Reading::Unavailable).is_none());
        let zero = update_history(&mut history, &Reading::Percent(0)).unwrap();
        assert_eq!(&*zero, &[[0, 0]]);
        assert_eq!(format_rate(0), "0 B/s");
        assert_eq!(format_rate(250), "<1 B/s");
        assert_eq!(format_rate(1_024_000), "1.0 KiB/s");
    }

    #[test]
    fn rate_baselines_distinguish_zero_missing_and_reset() {
        let interval = Duration::from_secs(2);
        let net = Target::Network("net0".into());
        let sample = |stat, text, index| Sample {
            cpu: cpu(stat),
            memory: None,
            storage: BTreeMap::new(),
            gpu: BTreeMap::new(),
            network: network_counters(text, "net0", index)
                .into_iter()
                .map(|v| ("net0".into(), v))
                .collect(),
        };
        let start = sample(
            "cpu 30 0 0 100 0 0 0 0 800 300",
            "net0: 200 0 0 0 0 0 0 0 5200",
            9,
        );
        let next = sample(
            "cpu 30 0 0 125 0 0 0 0 300 800",
            "net0: 200 0 0 0 0 0 0 0 7248",
            9,
        );
        assert_eq!(start.reading(&net, None), Reading::Pending);
        let old = Some((interval, &start));
        assert_eq!(next.reading(&Target::Cpu, old), Reading::Percent(0));
        assert_eq!(
            next.reading(&net, old),
            Reading::Network {
                receive: 0,
                transmit: 1_024_000
            }
        );
        assert_eq!(
            next.reading(&net, Some((MAX_AGE + interval, &start))),
            Reading::Pending
        );

        let reset = sample("cpu 0 0 0 5 0 0 0 0", "net0: 10 0 0 0 0 0 0 0 4000", 9);
        assert_eq!(reset.reading(&Target::Cpu, old), Reading::Pending);
        assert_eq!(reset.reading(&net, old), Reading::Pending);
        let recreated = sample("cpu 30 0 0 125 0 0 0 0", "net0: 200 0 0 0 0 0 0 0 7248", 10);
        assert_eq!(recreated.reading(&net, old), Reading::Pending);
        let gone = sample("", "", 9);
        assert_eq!(gone.reading(&net, old), Reading::Unavailable);
    }
}
