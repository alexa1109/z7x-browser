param([int]$Port = 5580, [ValidateSet(28, 30)][int]$Api = 28, [switch]$SoftwareCpu)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$qaRoot = Join-Path $projectRoot '.toolchain\qa'
$sdkRoot = Join-Path $projectRoot '.toolchain\sdk'
$avdHome = Join-Path $qaRoot 'avd'
$avdName = "z7x-qa-api$Api"
$avdPath = Join-Path $avdHome "$avdName.avd"
New-Item -ItemType Directory -Force -Path $avdPath | Out-Null
$avdIni = "avd.ini.encoding=UTF-8`npath=$avdPath`ntarget=android-$Api`n"
[IO.File]::WriteAllText((Join-Path $avdHome "$avdName.ini"), $avdIni)
$configuration = @'
AvdId=z7x-qa
PlayStore.enabled=false
abi.type=x86_64
avd.ini.displayname=Z7X headless Android 9 QA
avd.ini.encoding=UTF-8
disk.dataPartition.size=1536M
fastboot.forceColdBoot=yes
fastboot.forceFastBoot=no
hw.accelerometer=no
hw.audioInput=no
hw.battery=no
hw.camera.back=none
hw.camera.front=none
hw.cpu.arch=x86_64
hw.cpu.ncore=2
hw.dPad=yes
hw.device.name=tv_720p
hw.gps=no
hw.gpu.enabled=yes
hw.gpu.mode=swiftshader
hw.keyboard=yes
hw.lcd.density=160
hw.lcd.height=720
hw.lcd.width=1280
hw.mainKeys=yes
hw.ramSize=2048
hw.sensors.orientation=no
hw.sensors.proximity=no
hw.sdCard=no
hw.trackBall=no
image.sysdir.1=system-images\android-28\default\x86_64\
runtime.network.latency=none
runtime.network.speed=full
showDeviceFrame=no
skin.dynamic=yes
skin.name=1280x720
tag.display=Default Android
tag.id=default
vm.heapSize=256
'@
$configuration = $configuration.Replace('AvdId=z7x-qa', "AvdId=$avdName").Replace('android-28', "android-$Api")
[IO.File]::WriteAllText((Join-Path $avdPath 'config.ini'), $configuration)
$env:ANDROID_SDK_ROOT = $sdkRoot
$env:ANDROID_HOME = $sdkRoot
$env:ANDROID_AVD_HOME = $avdHome
$acceleration = 'on'
if ($SoftwareCpu) { $env:ANDROID_I_WANT_MY_TCG = 'yes'; $acceleration = 'off' }
$arguments = @('-avd', $avdName, '-port', $Port, '-no-window', '-no-audio', '-no-boot-anim', '-no-snapshot', '-gpu', 'swiftshader', '-accel', $acceleration, '-no-metrics')
$process = Start-Process -FilePath (Join-Path $sdkRoot 'emulator\emulator.exe') -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $qaRoot 'emulator.stdout.log') -RedirectStandardError (Join-Path $qaRoot 'emulator.stderr.log')
[IO.File]::WriteAllText((Join-Path $qaRoot 'emulator.pid'), [string]$process.Id)
Write-Output "Headless emulator launcher PID: $($process.Id)"
Write-Output "ADB serial: emulator-$Port"
Write-Output "Logs: $qaRoot"
