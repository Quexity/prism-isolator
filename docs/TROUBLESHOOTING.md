# Troubleshooting

## Prism cannot start the private network or TAP device

Prism uses `/dev/net/tun` for its private network. The 2.2.5 prerequisite check tests read/write access to the device path. That can pass even when the running kernel cannot open or use the TUN device.

If startup reports a TUN or TAP error, check the running kernel and whether its matching module tree exists:

```bash
uname -r
ls -ld "/lib/modules/$(uname -r)"
ls -l /dev/net/tun
```

If the module tree is missing after a kernel update, save your work and reboot into the installed kernel that has matching modules. If the tree is present but the TUN driver is unavailable, check your distro’s kernel package or ask your system administrator whether that kernel includes TUN support. Some kernels build the driver in.

On systems where TUN is a loadable module, an administrator can try `sudo modprobe -b tun`, which respects module blacklists. This has resolved some TAP startup failures. Try starting the session again after it succeeds. Prism does not load kernel modules or change device permissions.

For other startup errors, use **Copy diagnostics** on the affected session and review the report before sharing. [Diagnostics and other fixes](../MANUAL.md#copy-diagnostics)
