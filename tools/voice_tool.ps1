# Installs what the assistant speaks with into data\assistant\tool: Chatterbox Multilingual (Resemble AI, MIT), about 8 GB.
# Needs uv, Git and an NVIDIA card. Run it again to continue a stopped download.
#   powershell -ExecutionPolicy Bypass -File tools\voice_tool.ps1
param([string]$Folder = (Join-Path (Split-Path $PSScriptRoot) 'data\assistant\tool'))
$ErrorActionPreference = 'Stop'
$source = 'ab55923c27757c90cfcc407baa57dc25a7d25217'      # github.com/resemble-ai/chatterbox
$model = '5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18'       # huggingface.co/ResembleAI/chatterbox
$files = [ordered]@{
    've.pt' = '4b16d836bc598509860f6fa068165a8bb5e9ac84f05582dfcf278a5a372879f1'
    's3gen.pt' = '9b9ff07e60b20c136e2b1b3d7563a24604e8d2c4c267888d1ee929dd0151d2a3'
    't3_mtl23ls_v3.safetensors' = '5abca8321ede76f8e61f1cc0d19aea6c946b28871017ce8726f8a69203f05953'
    'grapheme_mtl_merged_expanded_v1.json' = '69632f47220a788a52ce2661d096453c5655e9bf25289d89a8d832c46ee07dbf'
    'conds.pt' = '6552d70568833628ba019c6b03459e77fe71ca197d5c560cef9411bee9d87f4e'
    'Cangjie5_TC.json' = '7073fd9de919443ae88e0bd2449917a65fe54898a4413ed1edcc4b67f28bce8c'
}
function Invoke-Step { param([string]$Exe, [string[]]$Rest) & $Exe @Rest; if ($LASTEXITCODE) { throw "$Exe stopped with $LASTEXITCODE" } }
foreach ($n in 'uv', 'git', 'curl.exe') { if (-not (Get-Command $n -ErrorAction SilentlyContinue)) { throw "$n is missing" } }
$models = Join-Path $Folder 'models'
New-Item -ItemType Directory -Force $models | Out-Null
$py = Join-Path $Folder 'venv\Scripts\python.exe'
if (-not (Test-Path $py)) { Invoke-Step uv @('venv', '--python', '3.12', (Join-Path $Folder 'venv')) }
Invoke-Step uv @('pip', 'install', '--python', $py, 'torch==2.6.0', 'torchaudio==2.6.0', '--index-url', 'https://download.pytorch.org/whl/cu124')
# Chatterbox's own pins, without gradio, which only its demo pages use.
Invoke-Step uv @('pip', 'install', '--python', $py, 'numpy>=1.24,<2', 'librosa==0.11.0', 's3tokenizer', 'transformers==5.2.0', 'diffusers==0.29.0',
    'resemble-perth>=1.0.1', 'conformer==0.3.2', 'safetensors==0.5.3', 'spacy-pkuseg', 'pykakasi==2.3.0', 'pyloudnorm', 'omegaconf', 'soundfile', 'setuptools<81')
Invoke-Step uv @('pip', 'install', '--python', $py, '--no-deps', "git+https://github.com/resemble-ai/chatterbox.git@$source")
foreach ($n in $files.Keys) {
    $f = Join-Path $models $n
    if (-not (Test-Path $f) -or (Get-FileHash $f).Hash -ne $files[$n]) {
        Invoke-Step curl.exe @('-fL', '--retry', '5', '-C', '-', '-o', $f, "https://huggingface.co/ResembleAI/chatterbox/resolve/$model/$n")
        if ((Get-FileHash $f).Hash -ne $files[$n]) { Remove-Item $f; throw "$n arrived damaged. Run this again." }
    }
    "ok  $n"
}
'The voice tool is ready. Next, record your voice: .venv\Scripts\python.exe -m hearoglyph.assistant.record'
