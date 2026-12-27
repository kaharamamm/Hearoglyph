Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
function New-Wav($voice, $text, $file) {
  $s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
  $s.Voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ? { $_.DisplayName -like "*$voice*" } | Select-Object -First 1
  $t = $asTask.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($s.SynthesizeTextToStreamAsync($text)))
  $in = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($t.Result)
  $out = [IO.File]::Create((Join-Path $PSScriptRoot $file)); $in.CopyTo($out); $out.Close()
  "$file $($s.Voice.DisplayName) $((Get-Item (Join-Path $PSScriptRoot $file)).Length)"
}
New-Wav 'Tolga' 'Merhaba, size ilk olarak şunu sormak istiyorum. Daha önce üzerinde çalıştığınız bir projede en çok zorlandığınız konu neydi?' 'tr1.wav'
New-Wav 'Tolga' 'Bir de bu sorunu çözerken hangi framework ve database tercihini yaptınız, nedenini de anlatır mısınız?' 'tr2.wav'
Add-Type -AssemblyName System.Speech
$z = New-Object System.Speech.Synthesis.SpeechSynthesizer
$z.SelectVoice('Microsoft Zira Desktop')
$z.SetOutputToWaveFile((Join-Path $PSScriptRoot 'en1.wav'))
$z.Speak('Now let us switch to English. How would you design a system that has to handle ten thousand requests per second?')
$z.Dispose()