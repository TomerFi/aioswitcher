Use the Bridge to discover devices and their state. The following excerpt will print all discovered devices for 60 seconds.

```python
import asyncio
from dataclasses import asdict
from aioswitcher.bridge import SwitcherBridge


async def print_devices(delay):
    def on_device_found_callback(device):
        print(asdict(device))  # (1)

    async with SwitcherBridge(on_device_found_callback):
        await asyncio.sleep(delay)


asyncio.run(print_devices(60))
```

1. for the callback types, check the device pacakge for implementations of [SwitcherBase](<https://aioswitcher.figenblat.com/codedocs/index.md#src.aioswitcher.device.SwitcherBase>).

> [!NOTE]
>
> Switcher devices broadcast a state message approximately every 4 seconds.

> [!WARNING]
>
> The bridge joins the multicast group on the interface the OS routes `239.145.145.145` through. On hosts with multiple NICs or VLANs, that can be the wrong interface, and then nothing is received and no warning is logged. If there is no route at all, the join fails with only a warning.
