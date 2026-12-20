# Pixel G1s Bluetooth LE protocol

This unofficial protocol description covers direct Bluetooth LE connections. It is based on [Pixel LCS for Android](https://www.pixelhk.com/software/app) and observations from a G1s with product ID 0C. Firmware revisions may differ.

Hardware tests on macOS confirmed white temperature, brightness, HSI, direct RGB and remote power. The controller sent all ten effect commands at 5% brightness. The device does not report which effect is visible.

## Transport

Scan for Pixel-G1s or G1s. Use Bluetooth base UUIDs with service FFE0, write FFE1 without response, and subscribe to FFE1 for device information. FFE2 can also return replies but sometimes fails on macOS. Keep the subscription until disconnect, clearing old pages for each read. FFE3 is used for mesh. Allow 100 ms between writes. Serialize all fragments for one command before starting another. The app-level messages have a checksum. Bluetooth link encryption was not determined.

Build a direct frame as follows. All multibyte integers here are big-endian.

1. Concatenate six zero bytes, a 16-bit command, an unsigned byte counting payload bytes, and the payload.
2. Compute CRC-16/MODBUS over those unescaped bytes, starting at FFFF with reflected polynomial A001. Append the high checksum byte first.
3. Escape just the length, payload and CRC. Replace 04 with 34 04, 0B with 34 0B and 34 with 34 00 in a single pass.
4. Add 04 at the front and 0B at the end.
5. Divide into chunks of at most 11 bytes. Prepend F1 DD, a byte equal to chunk length plus five, four zero bytes, then a sequence byte. Its high nibble is the total chunk count minus one, and its low nibble is the zero-based chunk index.

The two writes verified for hue 240°, saturation 100%, brightness 15% were

    f1 dd 10 00 00 00 00 10 04 00 00 00 00 00 00 01 43 06 00
    f1 dd 0d 00 00 00 00 11 f0 00 64 00 0f c4 2e 0b

## Commands in pixel_g1s.controller

Payload fields are unsigned 16-bit unless specified. Level and saturation are percentages from 0 to 100.

| Hex ID | Function | Payload |
|---|---|---|
| 0100 | Remote power | One byte, 00 off or 01 on |
| 0102 | Information | One byte, page 03, 02 or 01 |
| 0105 | Brightness | Level |
| 0111 | White | Kelvin 2500–8500, level |
| 0121 | Direct RGB | Red, green, blue (each 0–255), level |
| 0140 | Effect | Index, zero, level |
| 0143 | Color | Hue 0–360, saturation, level |

The CLI rgb command converts to 0143 for compatibility. The RGB tab and direct-rgb command use 0121.

The device reports ten effects. Their order follows the first ten Pixel LCS entries. Physical behavior of each index is unverified. Some effects flash.

| Index | Effect |
|---|---|
| 0 | Lightning 1 |
| 1 | Lightning 2 |
| 2 | Cinema |
| 3 | Police |
| 4 | Ambulance |
| 5 | Fire truck |
| 6 | RGB 1 |
| 7 | RGB 2 |
| 8 | SOS |
| 9 | Candlelight |

For indices 1, 2, 4 and 7 the vendor app initially encodes 37 as 36 and 100 as 101, then sends the requested level with 0105. The controller follows this convention.

## Information responses

FFE1 and FFE2 notifications observed here begin with ASCII AT+MESH, three routing bytes and the sequence byte, then the chunk and CR LF. Join chunks in order. Strip the delimiters, keep the six routing bytes and command intact, unescape the remaining fields, then verify length and CRC. Page requests may go unanswered. Retry missing pages once. All offsets below are zero-based within the decoded payload.

| Reply | Interpretation |
|---|---|
| 01B3 | Byte 0 mode bits 80 white, 40 tint, 20 RGB, 10 RGBW, 08 HSI, 04 effects. Byte 1 bit 80 signals power control. Bytes 3–4 and 5–6 give minimum and maximum kelvin. Last byte gives effect count. |
| 01B2 | Product ID at byte 0 and eight raw firmware bytes at 1–8. |
| 01B1 | On devices answering page 3, byte 7 is the power state, nonzero for on. |

This unit returned mode AC, power support 80, range 09C4–2134, effect count 0A, product 0C and firmware bytes 0101ac8000030804. No live knob positions are inferred.

## Other Pixel LCS commands

These IDs were observed in the multi-model app. They are outside this controller's implemented set. The G1s did not advertise tint (0112) or RGBW (0122). Other commands include identify (0145), firmware update request (0151), mesh ID (FF01), rename (FF03), and group assignment (FF04). None of these were sent. This list does not establish that the G1s accepts them or that every firmware command is known.
