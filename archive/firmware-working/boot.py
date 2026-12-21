# Trackball Buddy: second USB serial channel for the settings app (console stays for debugging).
import usb_cdc
usb_cdc.enable(console=True, data=True)
