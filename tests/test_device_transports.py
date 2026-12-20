import os
import unittest
from unittest.mock import Mock, call, patch

from pymtiger import ModbusClient, SerialPort, USBDevice
from pymtiger.modbus import _crc


class Transports(unittest.TestCase):
    def test_rts(self):
        backend = "_Windows" if os.name == "nt" else "_Posix"
        for tx in (True, False):
            with patch("pymtiger.serialio." + backend) as factory:
                io = factory.return_value
                io.transfer.side_effect = [1, 1, 0]
                with SerialPort("COM7", rs485_rts=tx) as port:
                    self.assertEqual(port.write(b"ab"), 2)
                    with self.assertRaises(TimeoutError):
                        port.write(b"x")
                self.assertEqual([c for c in io.mock_calls if c[0] != "transfer"],
                                 [call.rts(not tx), call.rts(tx), call.drain(), call.rts(not tx),
                                  call.rts(tx), call.rts(not tx), call.close()])

    def test_d2xx_modbus(self):
        driver = Mock()
        for name in ("OpenEx", "SetBaudRate", "SetDataCharacteristics", "SetFlowControl",
                     "SetTimeouts", "Close"):
            getattr(driver, "FT_" + name).return_value = 0
        data = bytes.fromhex("0103020000")
        response = bytearray(data + _crc(data))

        def transfer(handle, buf, size, count):
            if size == 8:
                count._obj.value = size
            else:
                buf[0] = response.pop(0)
                count._obj.value = 1
            return 0

        driver.FT_Read.side_effect = driver.FT_Write.side_effect = transfer
        loader = "ctypes.WinDLL" if os.name == "nt" else "ctypes.CDLL"
        with patch(loader, return_value=driver):
            with ModbusClient.rtu("d2xx://FT123") as client:
                self.assertEqual(list(client.read_registers(0, 1)), [0])
                with self.assertRaises(PermissionError):
                    client.write_register(0, 1)
            self.assertEqual(driver.FT_OpenEx.call_args.args[:2], (b"FT123", 1))
            self.assertEqual(driver.FT_SetDataCharacteristics.call_args.args[1:], (8, 0, 2))
            driver.FT_Close.assert_called_once()
            driver.FT_SetBaudRate.return_value = 3
            with self.assertRaises(OSError):
                SerialPort("d2xx://FT123")
            self.assertEqual(driver.FT_Close.call_count, 2)

    def setUp(self):
        import ctypes as c
        api = self.usb = Mock()
        self.devices = (c.c_void_p * 2)(1, 2)
        self.count = 1

        def devices(ctx, out):
            c.memmove(out, c.byref(c.c_void_p(c.addressof(self.devices))), c.sizeof(c.c_void_p))
            return self.count

        def descriptor(device, fields):
            fields[4:6] = [1, 2]
            fields[8] = 3
            return 0

        def open_device(device, out):
            out._obj.value = device.value
            return 0

        def serial(handle, key, buf, size):
            buf.value = b"a" if handle.value == 1 else b"b"
            return 1

        api.libusb_init.return_value = 0
        api.libusb_get_device_list.side_effect = devices
        api.libusb_get_device_descriptor.side_effect = descriptor
        api.libusb_open.side_effect = open_device
        api.libusb_get_string_descriptor_ascii.side_effect = serial
        api.libusb_claim_interface.return_value = 0
        api.libusb_release_interface.return_value = 0
        library = patch("pymtiger.usbio._library", return_value=api)
        library.start()
        self.addCleanup(library.stop)

    def open_usb(self, **opts):
        return USBDevice(1, 2, ep_in=129, ep_out=2, interface=1, timeout=.5, **opts)

    def test_usb(self):
        def transfer(dev, ep, buf, size, count, timeout):
            self.assertEqual(timeout, 500)
            if ep == 129:
                buf[:2] = [0, 255]
            else:
                self.assertEqual(ep, 2)
                self.assertEqual(bytes(buf), b"ab")
            count._obj.value = 2
            return 0

        fn = self.usb.libusb_bulk_transfer
        fn.side_effect = transfer
        with self.open_usb() as port:
            self.assertEqual(port.exchange(b"ab", 64), b"\x00\xff")
            fn.side_effect = [0, -7]
            with self.assertRaises(OSError):
                port.write(b"ab")
            with self.assertRaises(TimeoutError):
                port.read(64)
        port.close()
        self.usb.libusb_release_interface.assert_called_once()
        self.usb.libusb_exit.assert_called_once()
        with self.assertRaises(ValueError):
            port.read(1)

    def test_usb_selection(self):
        self.count = 2
        with self.assertRaises(ValueError):
            self.open_usb()
        with self.assertRaises(FileNotFoundError):
            self.open_usb(serial="c")
        self.usb.libusb_claim_interface.assert_not_called()
        with self.open_usb(serial="b"):
            self.assertEqual(self.usb.libusb_claim_interface.call_args.args[0].value, 2)
        self.assertEqual(self.usb.libusb_close.call_count, 6)
