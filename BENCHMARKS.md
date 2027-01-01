# JEMA benchmarks on .NET 10

The default profile saved **35.54%** across five complete six-track recordings. The CLI verified all eleven encodes byte for byte against their Float32 PCM inputs.

## Workload

The Release builds use .NET SDK 10.0.405, C# 14, .NET 10.0.16 x64, System.IO.Hashing 10.0.16 and ZstdSharp.Port 0.9.1. The test machine runs Windows build 26300 on an Intel Core i9-14900HX with 32 GiB RAM and NVMe storage.

The five inputs are 48 kHz recordings from the SPW Track Mix standard separation cache, labeled by increasing duration. Each recording has six stereo tracks (48 bytes per frame). The CLI decoded the cached files to interleaved Float32 PCM before timing. All sizes below count newly encoded archives including headers and indexes, without optional metadata. The source recordings are local and are not distributed.

## Storage

The default encoder uses 8192-frame blocks, Zstandard level 5, adaptive prediction up to order 16 and one worker.

| Recording | Raw PCM bytes | JEMA bytes | Space saved |
| --- | ---: | ---: | ---: |
| mix-01 | 430,665,168 | 279,015,922 | 35.21% |
| mix-02 | 454,557,696 | 300,143,269 | 33.97% |
| mix-03 | 480,492,144 | 295,654,727 | 38.47% |
| mix-04 | 492,345,504 | 313,263,316 | 36.37% |
| mix-05 | 538,705,920 | 356,777,255 | 33.77% |
| **Total** | 2,396,766,432 | 1,544,854,489 | 35.54% |

The synthetic controls use 44.1 kHz, one stereo track and one mono track. Each input contains 32 blocks. Random words use raw payloads, so the header and index add 820 bytes. The controls are excluded from the recording totals.

| Control | Raw PCM bytes | JEMA bytes | Space saved |
| --- | ---: | ---: | ---: |
| repeated | 3,145,728 | 126,339 | 95.98% |
| one-repeated-track | 3,145,728 | 1,572,614 | 50.01% |
| random-words | 3,145,728 | 3,146,548 | -0.03% |

## Playback workload

Each request reads all twelve channels of mix-01 for two seconds (96,000 frames). The benchmark primes the read path once and uses a fixed seed for random offsets. Raw PCM runs use 1,000 requests and JEMA runs use 500. JEMA timings include index access, decompression, inverse prediction and integrity checks.

Warm runs read the file into the OS cache first. Unbuffered runs bypass the Windows file data cache with 4096-byte alignment. These offline measurements exclude host playback and mixing.

| I/O regime | Format | P50 | P95 | P99 | Maximum |
| --- | --- | ---: | ---: | ---: | ---: |
| Warm | Raw PCM | 0.65 ms | 0.79 ms | 0.91 ms | 1.16 ms |
| Warm | JEMA | 19.86 ms | 22.97 ms | 28.71 ms | 43.16 ms |
| Unbuffered | Raw PCM | 1.27 ms | 1.47 ms | 1.62 ms | 22.98 ms |
| Unbuffered | JEMA | 22.16 ms | 25.34 ms | 30.13 ms | 49.61 ms |

## Encoding time budget

Each encode was timed once from process launch through exit, including PCM reads and archive writes. Verification ran separately. The default profile took **14.43–15.13 seconds per audio minute**.

| Recording | Duration | Default bytes | Encode time | Seconds per audio minute |
| --- | ---: | ---: | ---: | ---: |
| mix-01 | 186.92 s | 279,015,922 | 44.98 s | 14.44 |
| mix-02 | 197.29 s | 300,143,269 | 47.46 s | 14.43 |
| mix-03 | 208.55 s | 295,654,727 | 51.62 s | 14.85 |
| mix-04 | 213.69 s | 313,263,316 | 53.89 s | 15.13 |
| mix-05 | 233.81 s | 356,777,255 | 56.66 s | 14.54 |

The high-compression profile uses 16384-frame blocks, Zstandard level 13, deep prediction and four workers. The shortest, median and longest recordings each received 500 unbuffered two-second reads.

| Recording | Duration | High-compression bytes | Encode time | Seconds per audio minute | Read P99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| mix-01 | 186.92 s | 276,552,014 | 45.31 s | 14.54 | 41.65 ms |
| mix-03 | 208.55 s | 293,931,671 | 51.73 s | 14.88 | 34.55 ms |
| mix-05 | 233.81 s | 353,607,086 | 57.90 s | 14.86 | 35.75 ms |

All three high-compression runs met both local targets of 60 seconds per audio minute and 80 ms P99. Wall time depends on CPU capacity, storage and concurrent work. [Playback prefetch reference](https://github.com/GaBoron/SPW-Track-Mix/blob/5f18418/src/main/java/dev/gaboron/spwtrackmix/BassSourceDsp.java#L188-L210)

## Reproduce

Supply 48 kHz Float32 PCM with six interleaved stereo tracks as `stems.f32le` on Windows. Use a fresh output directory for the generated controls. The controls require Python and NumPy.

```powershell
dotnet build src/Jema.Tool -c Release
dotnet build research/Bench -c Release
$tool = 'src/Jema.Tool/bin/Release/net10.0/Jema.Tool.dll'
$bench = 'research/Bench/bin/Release/net10.0/Bench.dll'
$audioSeconds = (Get-Item stems.f32le).Length / (48000 * 48)
$elapsed = Measure-Command {
    dotnet $tool encode stems.f32le stems.jema 48000 2,2,2,2,2,2
}
if ($LASTEXITCODE -ne 0) { throw 'Encoding failed.' }
$elapsed.TotalSeconds * 60 / $audioSeconds
dotnet $tool verify stems.jema stems.f32le

dotnet $bench raw stems.f32le stems.jema 1000 0 96000
dotnet $bench jema stems.f32le stems.jema 500 0 96000
dotnet $bench raw stems.f32le stems.jema 1000 4096 96000
dotnet $bench jema stems.f32le stems.jema 500 4096 96000

$elapsed = Measure-Command {
    dotnet $tool encode stems.f32le compact.jema 48000 2,2,2,2,2,2 16384 13 --deep-prediction --workers=4
}
if ($LASTEXITCODE -ne 0) { throw 'Encoding failed.' }
$elapsed.TotalSeconds * 60 / $audioSeconds
dotnet $tool verify compact.jema stems.f32le
dotnet $bench jema stems.f32le compact.jema 500 4096 96000

python research/controls.py controls
foreach ($name in 'repeated', 'one-repeated-track', 'random-words') {
    dotnet $tool encode "controls/$name.f32le" "controls/$name.jema" 44100 2,1
    dotnet $tool verify "controls/$name.jema" "controls/$name.f32le"
}
```
