# System monitor keys

System monitors are read-only key assignments in the development build. A
monitor shows a live reading on the Deck and in Studio’s preview when the
selected layout and reading are available.

1. In **Keys & Dials**, select a key and open **Assign a control**. Search for
   CPU, Memory, Storage, Network, GPU usage, or GPU memory. **Plugins → Assign
   monitor…** opens the picker filtered to monitors.
2. Choose a source when prompted. **Storage** accepts a local mount point such
   as `/` or `/home`. **Network** takes a Linux interface name such as
   `enp3s0` or `wlan0` and shows receive and transmit rates. **GPU usage**
   and **GPU memory** have a **GPU** picker.
3. Choose **Display** and optionally change **Monitor color** or enable **Bold
   reading**. Choose **Save and Apply** to activate the monitor on the Deck.

| Display | What you see |
|---|---|
| **Number** | The current reading, such as `CPU: 4%` or `RAM: 21%` |
| **Line graph** | A trend over the latest 30 samples |
| **Histogram** | How often recent readings fell into each of five ranges |

## Choose a GPU

Studio lists detected AMD, NVIDIA, and Intel GPUs. The saved choice uses the
GPU’s PCI address so a different GPU does not silently take its place. Which
metrics are available depends on the card, driver, and installed tools.

| GPU | Where the reading comes from |
|---|---|
| AMD | The `amdgpu` kernel driver when it exposes usage or VRAM counters |
| NVIDIA | The NVIDIA driver and its matching `nvidia-smi` utility |
| Intel | `xpu-smi` 2.x with the Intel Level Zero GPU runtime on supported cards |

If a reading is unavailable, check the hint for the selected GPU in Studio. It
can identify a missing tool or driver. When a tool is already installed, check
whether the selected card exposes the particular metric requested.

## Read the status

- **Waiting** means the sampler needs a fresh reading. Rate-based readings
  such as CPU utilization and network traffic need successive samples.
- **Unavailable** means the requested source or metric cannot be read.
- **Stale** means the last reading is too old to show as current.

[Back to the Studio user guide](USER_GUIDE.md#add-a-system-monitor)
