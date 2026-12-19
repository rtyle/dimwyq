# dimwyq - Smart Dimmer for LiftMaster 837LM myQ Garage Light

## Motivation

A
[LiftMaster 837LM](https://www.liftmaster.com/myq-smart-led-garage-light/p/837LMMC)
smart LED garage light is under complete control of the
[myQ](https://myq.com)
system.
While this system does allow manual operation of these lights with a wall control,
it is limited to on or off for all the lights associated with an opener.
Control can also be done through the myQ phone
[app](https://myQ.com/app).

Because myQ is a closed system,
these lights cannot be integrated into a broader and more capable smart home
and they cannot be dimmed – until now.

![](README/dimwyq.png)

By replacing the PCB in an 837LM with one running
[ESPHome](https://esphome.io/)
firmware, control over the light can be taken by any ESPHome capable smart home.
The light can be turned on, off and dimmed under such control
just like any other dimmer in the smart home.

Adding a [ratgdo](https://ratcloud.llc/) device to the LiftMaster opener
and integrating it with your smart home,
control over an 837LM might consider the LiftMaster/myQ intent for the light
in addition to whatever other smart home triggers make sense.

## dimwyq Features

* Drop-in replacement for the 837LM PCB
* ESPHome interoperability
* Dimming capability
* Complements the ratgdo device connected to the opener

## Architecture

### Software

[ESPHome](https://esphome.io/) is used because of its ability to support our chosen hardware
and its ability to integrate into your smart home.
**dimwyq** can be integrated into any smart home that is compatible with ESPHome devices.

* [Home Assistant and ESPHome](https://esphome.io/guides/getting_started_hassio/)
* [Homey with ESPHome Controller](https://homey.app/en-us/app/com.ugrbnk.esphome/ESPHome-Controller/)

## Deployment

### Hardware

The
[PCB](kicad/projects/board)
is designed in
[KiCad](https://kicad.org)
and
[gerber](kicad/projects/board/board.zip)
products can be used to fabricate it at a board manufacturer like
[JLCPCB](https://jlcpcb.com/).
The PCB must be assembled from compatible
[parts](https://www.mouser.com/en/Tools/SavedCart/Details?savedCartGuid=749377c2-16c8-4dae-9bed-091e8d9454e0).

The PCB was *intended* to be a drop-in replacement for the original PCB.
Oops!
The curved top edge may need to be sanded down to fit the shape of the enclosure.
The bottom right corner either needs to be clipped of at a 45 degree angle to slip past an enclosure support structure
or that support structure needs to be shaved down to accomodate the PCB.

### Software

These instructions are written for a Fedora Linux platform.
Similar steps may be taken for other Linux, MacOS or Windows platforms.

Get the source from this repository by the appropriate method:

    git clone https://github.com/rtyle/dimwyq.git
    git clone git@github.com:rtyle/dimwyq.git

All commands documented here are executed from this directory.

    cd dimwyq

Install python

    sudo dnf install python

Create a python virtual environment for this project.

    python -m venv .venv

Activate the virtual environment every time you want to use ESPHome within this project.

    source .venv/bin/activate

With your virtual environment activated, install ESPHome using pip:

    pip install esphome

Configure secrets.yaml.

    cp config/secrets{.example,}.yaml; vi config/secrets.yaml

These secrets will be protected by flash encryption on/by the device.

Test the ESPHome configuration.

    esphome config config/main.yaml

Substitutions can be made on the esphome command line to override the defaults.
For example,

    esphome \
        -s name dimwyq-garage\
        -s logger_level DEBUG\
        -s debug true\
        config main.yaml

By default, `${name}` in the YAML configuration, is substituted with `dimwyq`.
This will be used to name the `esphome` component and must follow the
[ESPHome core configuration](https://esphome.io/components/esphome/) guidelines.

Choice of a different name will require a different `${name}_.yaml` file.

    cp config/{dimwyq,${name}}_.yaml; vi config/${name}_.yaml

By default, this file is empty but one can use it to override some configuration settings.
For example, this could be used to override any of the default `!secret` selections.

    api:
      encryption:
        key: !secret dimwyq-garage-api-encryption-key
    
The first firmware flash of this ESPHome configuration
must be done with a USB cable between your computer and the PCB.
Press the RESET button on the board while BOOT is held down
before the first time the device is flashed.
**Do not interrupt this first boot!**

    esphome run config/main.yaml

Upon the first boot after the first flash,
the secondary boot loader will encrypt the content of the flash in place.
Subsequently, only use ESPHome to flash Over The Air (OTA)
as ESPHome flashing by USB will cause the firmware to be unencrypted
which will upset the first stage bootloader to no end:

    [11:31:08.073]invalid header: 0xb849da3a
    ...

To recover from this problem, the device must be flashed properly:

    bin=config/.esphome/build/dimwyq/build
    esptool --chip esp32s3 --port /dev/ttyACM0 write-flash --encrypt 0x0 $bin/firmware.factory.bin

Once operational ESPHome based firmware is on the board,
it will not be necessary to use the BOOT and RESET buttons
to load new firmware.

Use the --reset option to reset the device and monitor the logs from the very start.

    esphome logs config/main.yaml --reset

### Wi-Fi (Re-)Provisioning

Wi-Fi credentials are best set by one of the following three methods,
in order of preference ...

#### Wi-Fi Easy Connect

[Wi-Fi Easy Connect](https://www.wi-fi.org/beacon/dan-harkins/wi-fi-easy-connect-simple-and-secure-onboarding-for-iot)
is a simple and secure way to onboard IoT devices
based on the Device Provisioning Protocol (DPP).

To support this, a QR code should be generated and affixed to the device
that encodes the DPP URI logged at boot time.
This is of the form

`DPP:C:81/6;M:00:01:02:03:04:05;I:dimwyq;K:<base64 public key>;;`

Where DPP: is followed by four fields expressed as key:value pairs. By key, the

* C value is the channel list as opclass/channel. Class 81 is the 2.4 GHz class.
* M value is the device's MAC address
* I value is free text device_info (${name} from YAML)
* K value is the bootstrap public key and is the only required field.

Connect the phone to the desired Wi-Fi network and scan the QR code.
A dialog should be presented that offers to share this Wi-Fi with the **dimwyq** device.

Easy Connect is still an evolving protocol. 
Of known platforms that support this QR code method are some Android smartphones
with Android 10 or higher.
Some Samsung Galaxy phones require using Google Lens to scan the QR code
instead of the default camera app.

#### Captive Portal

AP mode will automatically be enabled on the device
after failing to connect in STA mode for 90 seconds.
A captive portal will be run on the device so that
any browser access by a client on the device's AP network
will open up a Wi-Fi configuration page on the device
where STA mode Wi-Fi credentials can be entered.

To support this, a Wi-Fi join QR code should be generated and affixed to the device.
This is of the form

`WIFI:T:WPA;S:ssid;P:password;;`

Where WIFI: is followed by three fields expressed as key-value pairs. By key, the

* T value is the auth type supported by ESPHome (`WPA`)
* S value is the wifi component's ap.ssid value (${name} from YAML)
* P value is the wifi-ap-password secret value (from config/secrets.yaml)

S and P values must backslash-escape these characters: `\ ; , : "`.
Field order does not matter.

This should trigger captive portal detection on the device scanning the QR code.
The client should be directed to the captive portal page.
Otherwise, manually browse to any path under the root
as the root path will route to the device's web_server page.

    http://192.0.2.1/path

#### ESPHome Web

Connect the device to your computer and use
[ESPHome Web](https://web.esphome.io)
to re-provision Wi-Fi settings on the device.
Reset the device and try again if there are connection problems.

### QR Codes

To support simple access to **dimwyq** documentation and Wi-Fi provisioning tools,
it is nice to affix QR codes to the 837lm.
The `qrcodes` directory has a tool for generating these QR codes.
The Wi-Fi Easy Connect and Wi-Fi Captive Portal QR codes
grant power over changing the Wi-Fi credentials.
The values they encode depend on the `config/secrets.yaml` deployed.
Protect these QR codes accordingly.

This example creates a grid of QR codes suitable for pasting on the inside of an 837lm enclosure.
Edit the cells.txt file to change the Wi-Fi Easy Connect and Wi-Fi Captive Portal values
for this deployment.
Print using a program that respects the DPI encoded in the PNG output.

    pip install qrcode pillow
    cd qrcodes
    cp cells.{example.,}txt
    vi cells.txt
    python qrgrid.py -H .9in < cells.txt > qrgrid.png
    gimp qrgrid.png

![](README/qrgrid.png)

## Usage

By pressing the integrated dim button, the light will toggle on and off.
Holding the button will dim the light to the desired brightness, including off.

During normal operation, the on-board LED will be white and its brightness will reflect the brightness of the light.
A red LED means that the device cannot connect to Wi-Fi.
A magenta LED suggests that its Wi-Fi is ready to be provisioned using Wi-Fi Easy Connect or Captive Portal.

[Homey](https://homey.app/) integration can be done using [ESPHome Controller](https://homey.app/en-us/app/com.ugrbnk.esphome/ESPHome-Controller)'s
ESPHome Light. Name the device, identify it by a static IP address or dynamic mDNS name (e.g. dimwyq.local) and enter the api-key from config/secrets.yaml. Use the device in an [advanced flow](https://homey.app/en-us/features/advanced-flow/) to react to events.

[Home Assistant](https://www.home-assistant.io/) integration should be similar.

