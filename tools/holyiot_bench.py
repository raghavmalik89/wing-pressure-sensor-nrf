"""Program the bench module and capture RTT channel 0 with host monotonic time."""
import argparse
import ctypes as ct
import hashlib
import os
from pathlib import Path
import re
import subprocess
import time

from intelhex import IntelHex

SEGGER = Path(r"C:\Program Files\SEGGER\JLink_V924a")
NM = Path(r"C:\ncs\toolchains\dcbdc366a1\opt\zephyr-sdk\gnu\arm-zephyr-eabi\bin\arm-zephyr-eabi-nm.exe")
PROBE = 69660487
HOLYIOT_DEVICE_ID = 0x9F8829D773817271
DCDCEN = 0x40000578


def checked(action, result):
    if result < 0:
        raise RuntimeError(f"{action} failed: {result}")


def command(probe, name):
    reply = ct.create_string_buffer(512)
    checked(name, probe.JLINKARM_ExecCommand(name.encode(), reply, len(reply)))
    if reply.value:
        raise RuntimeError(f"{name}: {reply.value!r}")


def read_memory(probe, address, size):
    words = (size + 3) // 4
    data = (ct.c_uint32 * words)()
    status = (ct.c_uint8 * words)()
    count = probe.JLINKARM_ReadMemU32(address, words, data, status)
    if count != words or any(status):
        raise RuntimeError(f"Readback at {address:#x}: {count}/{words} words, status {list(status)[:4]}")
    return bytes(data)[:size]


def target_mv(probe):
    status = ct.create_string_buffer(128)
    checked("VTref", probe.JLINKARM_GetHWStatus(status))
    return int.from_bytes(status.raw[:2], "little")


def wait_power_cycle(probe, log, timeout_s):
    deadline = time.monotonic() + timeout_s
    saw_off = False
    print("Waiting for target-only power cycle", file=log, flush=True)
    while time.monotonic() < deadline:
        mv = target_mv(probe)
        if not saw_off and mv < 300:
            saw_off = True
            print(f"Power removed VTref={mv} mV", file=log, flush=True)
        elif saw_off and 3000 <= mv <= 3600:
            print(f"Power restored VTref={mv} mV", file=log, flush=True)
            return
        # Refresh the USB session even before power loss. Some probes cache VTref.
        probe.JLINKARM_Close()
        time.sleep(0.4)
        checked("Select probe", probe.JLINKARM_EMU_SelectByUSBSN(PROBE))
        error = probe.JLINKARM_OpenEx(None, None)
        if error or not probe.JLINKARM_IsOpen():
            raise RuntimeError(f"Probe reopen failed: {error!r}")
    raise RuntimeError("Target power cycle was not observed")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("transcript", type=Path)
    parser.add_argument("--seconds", type=int, default=68)
    parser.add_argument("--readback-only", action="store_true")
    parser.add_argument("--external-supply", action="store_true", help="disable probe target power")
    parser.add_argument("--expect-dcdc", action="store_true", help="Require POWER.DCDCEN=1 after startup")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--system-reset", action="store_true", help="Verify image and assert SYSRESETREQ")
    mode.add_argument("--cold", type=int, metavar="WAIT_S", help="Wait for target-only power cycle and attach without reset")
    mode.add_argument("--attach", action="store_true", help="Attach to a running target without reset")
    args = parser.parse_args()
    attach = args.attach or args.cold
    if attach and not args.readback_only:
        parser.error("Attach modes require --readback-only")
    output = args.build / "zephyr"
    hex_path = output / "zephyr.hex"
    image = IntelHex(str(hex_path))
    if image.minaddr() != 0 or image.maxaddr() >= 512 * 1024:
        raise ValueError("Expected standalone nRF52832 code-flash image")
    symbols = subprocess.check_output([NM, output / "zephyr.elf"], text=True)
    address = int(re.search(r"^([0-9a-fA-F]+) \w _SEGGER_RTT$", symbols, re.M)[1], 16)
    with os.add_dll_directory(str(SEGGER)), args.transcript.open("x", encoding="utf-8") as log:
        probe = ct.CDLL(str(SEGGER / "JLink_x64.dll"))
        command(probe, "DisableAutoUpdateFW")
        command(probe, "SuppressGUI 1")
        checked("Select probe", probe.JLINKARM_EMU_SelectByUSBSN(PROBE))
        probe.JLINKARM_OpenEx.restype = ct.c_char_p
        error = probe.JLINKARM_OpenEx(None, None)
        if error or not probe.JLINKARM_IsOpen():
            raise RuntimeError(f"USB open failed: {error!r}")
        try:
            if probe.JLINKARM_GetSN() != PROBE:
                raise RuntimeError("Unexpected probe")
            if args.external_supply:
                command(probe, "SupplyPower = 0")
                print("J-Link target power commanded off", file=log, flush=True)
            mv = target_mv(probe)
            print(f"J-Link {PROBE} VTref={mv} mV SWD=1000 kHz", file=log, flush=True)
            if not 3000 <= mv <= 3600:
                raise RuntimeError(f"Target reference voltage {mv} mV")
            if attach:
                if args.cold:
                    wait_power_cycle(probe, log, args.cold)
                command(probe, "device = Cortex-M4")
                command(probe, "ForceAttachTarget = 1")
            else:
                command(probe, "device = NRF52832_XXAA")
            command(probe, "InhibitConnectRetries = 1")
            checked("Select SWD", probe.JLINKARM_TIF_Select(1))
            probe.JLINKARM_SetSpeed(1000)
            checked("Connect", probe.JLINKARM_Connect())
            if read_memory(probe, 0x10000100, 8) != bytes.fromhex("32 28 05 00 30 45 41 41"):
                raise RuntimeError("Unexpected target")
            ficr_id = int.from_bytes(read_memory(probe, 0x10000060, 8), "little")
            print(f"FICR DEVICEID={ficr_id:016X}", file=log, flush=True)
            # The Holyiot and custom PCB use the same MCU part. Check the fixture ID before writing.
            if not args.readback_only and ficr_id != HOLYIOT_DEVICE_ID:
                raise RuntimeError("Programming is restricted to the registered Holyiot bench module")
            if not args.readback_only:
                checked("Program", probe.JLINK_DownloadFile(os.fsencode(hex_path), 0))
            for start, end in image.segments():
                for base in range(start, end, 4096):
                    stop = min(base + 4096, end)
                    if read_memory(probe, base, stop-base) != image.tobinarray(start=base, end=stop-1).tobytes():
                        raise RuntimeError(f"Flash mismatch at {base:#x}")
            print(f"Image verified SHA256={hashlib.sha256(hex_path.read_bytes()).hexdigest()}", file=log, flush=True)
            if not attach:
                checked("Halt", probe.JLINKARM_Halt())
                checked("Clear stale RTT signature", probe.JLINKARM_WriteU32(address, 0))
                if read_memory(probe, address, 4) != bytes(4):
                    raise RuntimeError("Failed to clear RTT signature")
                if not args.system_reset:
                    command(probe, "SetResetType = 1")
                    probe.JLINKARM_Reset()
                    if probe.JLINKARM_HasError() or not probe.JLINKARM_IsHalted():
                        raise RuntimeError("Reset and halt failed")
                    pc = probe.JLINKARM_ReadReg(15)
                    vector = int.from_bytes(read_memory(probe, 4, 4), "little")
                    print(f"Reset PC={pc:#010x} vector={vector:#010x}", file=log, flush=True)
            command(probe, f"SetRTTAddr 0x{address:08x}")
            checked("RTT start", probe.JLINK_RTTERMINAL_Control(0, None))
            if args.system_reset:
                checked("Assert SYSRESETREQ", probe.JLINKARM_WriteU32(0xE000ED0C, 0x05FA0004))
                if probe.JLINKARM_IsHalted():
                    probe.JLINKARM_Go()
            elif not attach:
                probe.JLINKARM_Go()
            seen_banner = False
            data = ct.create_string_buffer(4096)
            partial = b""
            start = time.monotonic()
            while time.monotonic() - start < args.seconds:
                n = probe.JLINK_RTTERMINAL_Read(0, data, len(data))
                if n == -2:
                    n = 0
                checked("RTT read", n)
                if n:
                    lines = (partial + data.raw[:n]).split(b"\n")
                    partial = lines.pop()
                    elapsed = time.monotonic() - start
                    for line in lines:
                        seen_banner |= b"Holyiot YJ-16013 RTT0 start" in line
                        print(f"{elapsed:.6f} {line.decode('ascii', errors='replace').rstrip()}", file=log)
                    log.flush()
                time.sleep(0.01)
            checked("RTT stop", probe.JLINK_RTTERMINAL_Control(1, None))
            if not seen_banner:
                checked("Halt for startup diagnosis", probe.JLINKARM_Halt())
                pc = probe.JLINKARM_ReadReg(15)
                signature = read_memory(probe, address, 16)
                probe.JLINKARM_Go()
                raise RuntimeError(f"Startup banner absent. PC={pc:#010x}, RTT signature={signature!r}")
            if args.expect_dcdc:
                dcdc = int.from_bytes(read_memory(probe, DCDCEN, 4), "little")
                print(f"POWER.DCDCEN[0x{DCDCEN:08x}] = {dcdc:#010x}", file=log, flush=True)
                if dcdc != 1:
                    raise RuntimeError("DC/DC regulator is not enabled")
        finally:
            probe.JLINKARM_Close()


if __name__ == "__main__":
    main()
