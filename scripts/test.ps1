[CmdletBinding()]
param([switch]$Offline, [string]$Python = 'python')

$ErrorActionPreference = 'Stop'
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$javac = Join-Path $projectRoot '.toolchain\jdk\bin\javac.exe'
$java = Join-Path $projectRoot '.toolchain\jdk\bin\java.exe'
if (!(Test-Path -LiteralPath $javac) -or !(Test-Path -LiteralPath $java)) {
    throw 'Project-local JDK is missing. Run: python scripts/bootstrap.py'
}

# Host-test dependency only. The Android APK uses the system org.json implementation.
# JSON-java 20240303, Maven Central, immutable version and verified SHA-256.
$jsonUrl = 'https://repo.maven.apache.org/maven2/org/json/json/20240303/json-20240303.jar'
$jsonSha256 = '3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed'
$jsonJar = Join-Path $projectRoot '.toolchain\libraries\json-test.jar'
if (!(Test-Path -LiteralPath $jsonJar)) {
    if ($Offline) { throw 'Pinned JSON test JAR is not cached; run without -Offline once.' }
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($jsonJar)) | Out-Null
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $partial = $jsonJar + '.part'
    Write-Host 'Downloading pinned JSON host-test dependency...'
    Invoke-WebRequest -UseBasicParsing -Uri $jsonUrl -OutFile $partial
    $actual = (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $jsonSha256) { throw 'JSON test JAR checksum mismatch; cached partial was not installed.' }
    Move-Item -LiteralPath $partial -Destination $jsonJar -Force
}
if ((Get-FileHash -LiteralPath $jsonJar -Algorithm SHA256).Hash.ToLowerInvariant() -ne $jsonSha256) {
    throw 'Cached JSON test JAR checksum mismatch; remove .toolchain/libraries/json-test.jar and retry.'
}

$outputPath = Join-Path $projectRoot 'build\host-tests'
[System.IO.Directory]::CreateDirectory($outputPath) | Out-Null
$sources = @(
    'tests\store-stubs\android\content\Context.java',
    'tests\store-stubs\android\content\SharedPreferences.java',
    'tests\store-stubs\android\os\Bundle.java',
    'tests\store-stubs\android\os\Handler.java',
    'tests\store-stubs\android\os\Looper.java',
    'app\src\main\java\com\lantern\tvbrowser\UrlUtils.java',
    'app\src\main\java\com\lantern\tvbrowser\BrowserTabs.java',
    'app\src\main\java\com\lantern\tvbrowser\HomeShortcuts.java',
    'app\src\main\java\com\lantern\tvbrowser\BrowserStore.java',
    'app\src\main\java\com\lantern\tvbrowser\GoogleBookmarkSync.java',
    'app\src\main\java\com\lantern\tvbrowser\PhoneRemoteServer.java',
    'proxy\src\main\java\com\lantern\tvproxy\ProxyProfileStore.java',
    'proxy\src\main\java\com\lantern\tvproxy\SubscriptionLink.java',
    'proxy\src\main\java\com\lantern\tvproxy\ClashConfig.java',
    'tests\SubscriptionLinkTest.java',
    'tests\UrlUtilsTest.java',
    'tests\BrowserTabsTest.java',
    'tests\HomeShortcutsTest.java',
    'tests\GoogleBookmarkSyncTest.java',
    'tests\PhoneRemoteServerProtocolTest.java',
    'tests\BrowserStoreTest.java',
    'tests\ProxyProfileStoreTest.java'
) | ForEach-Object { Join-Path $projectRoot $_ }
$compileArguments = @('-encoding', 'UTF-8', '--release', '8', '-Xlint:-options', '-cp', $jsonJar, '-d', $outputPath) + $sources
& $javac @compileArguments
if ($LASTEXITCODE -ne 0) { throw "Host-test compilation failed with exit code $LASTEXITCODE" }

$classPath = $outputPath + [System.IO.Path]::PathSeparator + $jsonJar
foreach ($test in @('UrlUtilsTest', 'com.lantern.tvbrowser.BrowserTabsTest', 'com.lantern.tvbrowser.HomeShortcutsTest', 'com.lantern.tvbrowser.GoogleBookmarkSyncTest', 'com.lantern.tvbrowser.PhoneRemoteServerProtocolTest', 'BrowserStoreTest', 'com.lantern.tvproxy.ProxyProfileStoreTest', 'com.lantern.tvproxy.SubscriptionLinkTest')) {
    & $java '-cp' $classPath $test
    if ($LASTEXITCODE -ne 0) { throw "$test failed with exit code $LASTEXITCODE" }
}
# These tests extract production lifecycle methods and exercise them with host
# doubles. They do not establish Android rendering or device codec behavior.
foreach ($test in @(
    'tests/test_main_video_lifecycle.py',
    'tests/test_tab_page_lifecycle.py',
    'tests/test_remote_webview_lifecycle.py',
    'scripts/popup-menu-paging-host-test.py',
    'scripts/page-scroll-dispatch-host-test.py',
    'scripts/popup-navigation-default-host-test.py'
)) {
    & $Python '-B' '-X' 'utf8' (Join-Path $projectRoot $test)
    if ($LASTEXITCODE -ne 0) { throw "$test failed with exit code $LASTEXITCODE" }
}
Write-Host 'Java and lifecycle host suites passed. Device media acceptance is separate; test doubles are not packaged in the APK.'
