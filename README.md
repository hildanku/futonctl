# futonctl
> **Fūton in your hand**

## Background
It all started with a very noisy and vibrating fan (because my fan bearing was damaged) :(, so I thought that if I maximized the CPU fan speed, the fan vibration would decrease, but it didn't, so this tool only controls the fan.

## Feature
- Check current fan status
- Control fan speed manually
- Command line script and GTK4 desktop GUI

## Preinstall
The `thinkpad_acpi` driver has to expose the fan control interface. Load it with fan control enabled:

```bash
sudo modprobe thinkpad_acpi fan_control=1
```

To keep it after reboot:

```bash
echo "options thinkpad_acpi fan_control=1" | sudo tee /etc/modprobe.d/thinkpad_acpi.conf
```

Verify that `/proc/acpi/ibm/fan` exists and reports a speed:

```bash
cat /proc/acpi/ibm/fan
```

See also: https://askubuntu.com/questions/22108/how-to-control-fan-speed

## Installation

### CLI
```bash
git clone https://github.com/hildanku/futonctl.git
cd futonctl
chmod +x control.sh
./control.sh <ARG>
```

### GUI
The GUI is written in Python with GTK4 and libadwaita. It runs as your normal user and asks for authentication through `pkexec` only when it needs to write the fan level.

Requirements (Ubuntu 22.04+):

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 policykit-1
```

Install the helper, PolicyKit action, GUI and desktop entry:

```bash
cd gui
chmod +x install.sh futonctl-helper.sh futonctl-gui.py
sudo ./install.sh
```

Then launch it from the application menu or with:

```bash
futonctl-gui
```

To remove it, delete the installed files:

```bash
sudo rm /usr/local/libexec/futonctl-helper \
        /usr/local/bin/futonctl-gui \
        /usr/local/share/polkit-1/actions/io.github.hildanku.futonctl.policy \
        /usr/local/share/applications/futonctl.desktop
```

## Usage

### CLI
```bash
./control.sh status # show current fan state
./control.sh auto   # switch back fan to auto mode
./control.sh full   # max cooling
./control.sh <level 0-7> # example ./control.sh 5, set fan to level 5
```

### GUI
- **Speed card** shows the current fan RPM, refreshed every 2 seconds.
- **Status** lists the driver state, active mode and CPU temperature.
- **Control** lets you pick `Auto`, `Manual` (slider 0-7) or `Full speed`, then press `Apply`.
- Each `Apply` triggers a `pkexec` password prompt; the helper validates the value before writing it.

## How it works
`/proc/acpi/ibm/fan` is owned by root and can only be written by root. The GUI itself stays unprivileged: it reads the file directly for status, and delegates writes to `futonctl-helper` through `pkexec`. The helper accepts only `auto`, `full` or a level from `0` to `7`, so no arbitrary command can be run through it.

## Tested On
This has been tested and confirmed working on:

- **Laptop**: Lenovo ThinkPad T430  
- **OS**: Ubuntu 22.04.5 LTS x86_64  
- **Kernel**: 6.8.0-79-generic  
- **CPU**: Intel i5-3210M (4) @ 3.10GHz  
- **Desktop**: GNOME (Wayland)

⚠️ Note: This tool relies on the `thinkpad_acpi` driver.  
It is intended for ThinkPad machines and may not work on other laptops.

## Future Enhancement
- TBA

Thank you!
