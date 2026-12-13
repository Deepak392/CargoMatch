[CmdletBinding()]
param([switch]$Intercity)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root '.dispatch-routing'
$graph = Join-Path $work 'graph'
$source = Join-Path $work 'tamil-nadu.osm.pbf'
$download = 'https://download.openstreetmap.fr/extracts/asia/india/tamil_nadu-latest.osm.pbf'
$bounds = '79.63,12.55,80.48,13.58'
if ($Intercity) {
    $graph = Join-Path $work 'chennai-bengaluru'
    $bounds = '77.28,12.36,80.48,13.58'
}
$image = 'ghcr.io/project-osrm/osrm-backend:26.10-assertions-debian@sha256:2bab2890bae1b63b67c49db263d5306cbc15df668675da9f34fd0974d55a226c'
$toolImage = 'cargomatch-dispatch-map-tools:local'

function Invoke-CheckedDocker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed: $($args[0]) (exit $LASTEXITCODE)." }
}

function Get-RoadData($url, $path) {
    if (Test-Path -LiteralPath $path) { return }
    & curl.exe --fail --location --continue-at - --silent --show-error --retry 2 --max-time 600 --output "$path.part" $url
    if ($LASTEXITCODE -ne 0) { throw "Could not download the OpenStreetMap extract from $url." }
    Move-Item -LiteralPath "$path.part" -Destination $path
}

if (Test-Path -LiteralPath $graph) {
    if (Test-Path -LiteralPath (Join-Path $graph 'chennai.osrm.mldgr')) {
        Write-Output "Chennai routing graph is already prepared in $graph."
        return
    }
    throw "The graph folder exists with incomplete data: $graph"
}

New-Item -ItemType Directory -Path $work -Force | Out-Null
Get-RoadData $download $source
if ($Intercity) {
    $adjacentDownload = 'https://download.openstreetmap.fr/extracts/asia/india/karnataka-latest.osm.pbf'
    $adjacentSource = Join-Path $work 'karnataka.osm.pbf'
    Get-RoadData $adjacentDownload $adjacentSource
}

$recipe = @"
FROM $image
USER root
RUN apt-get update && apt-get install -y --no-install-recommends osmium-tool && rm -rf /var/lib/apt/lists/*
"@
$recipe | docker build -t $toolImage -f - $PSScriptRoot
if ($LASTEXITCODE -ne 0) { throw 'Could not build the temporary map tooling image.' }

$stage = "build-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path (Join-Path $work $stage) | Out-Null
$mount = "type=bind,source=$work,target=/work"
$prefix = "/work/$stage/chennai"
$sourceInDocker = '/work/' + (Split-Path -Leaf $source)
$mapFile = "$prefix.osm.pbf"
if ($Intercity) {
    Invoke-CheckedDocker run --rm --mount $mount $toolImage osmium extract -b $bounds -s complete_ways --set-bounds -o "$prefix-tn.osm.pbf" $sourceInDocker
    Invoke-CheckedDocker run --rm --mount $mount $toolImage osmium extract -b $bounds -s complete_ways --set-bounds -o "$prefix-ka.osm.pbf" /work/karnataka.osm.pbf
    Invoke-CheckedDocker run --rm --mount $mount $toolImage osmium merge -o $mapFile "$prefix-tn.osm.pbf" "$prefix-ka.osm.pbf"
} else {
    Invoke-CheckedDocker run --rm --mount $mount $toolImage osmium extract -b $bounds -s complete_ways --set-bounds -o $mapFile $sourceInDocker
}
Invoke-CheckedDocker run --rm --mount $mount $toolImage osmium check-refs $mapFile
Invoke-CheckedDocker run --rm --mount $mount $image osrm-extract --threads 2 -p /opt/car.lua "$prefix.osm.pbf"
Invoke-CheckedDocker run --rm --mount $mount $image osrm-partition --threads 2 "$prefix.osrm"
Invoke-CheckedDocker run --rm --mount $mount $image osrm-customize --threads 2 "$prefix.osrm"
Invoke-CheckedDocker run --rm --mount $mount $image osrm-routed --algorithm mld --threads 2 --trial=true "$prefix.osrm"

$checksum = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
$sourceInfo = (Invoke-CheckedDocker run --rm --mount $mount $toolImage osmium fileinfo --json $sourceInDocker) | ConvertFrom-Json
$provenance = @("Source: $download", "Source SHA-256: $checksum", "OSM snapshot: $($sourceInfo.header.option.osmosis_replication_timestamp)")
if ($Intercity) {
    $adjacentChecksum = (Get-FileHash -LiteralPath $adjacentSource -Algorithm SHA256).Hash.ToLowerInvariant()
    $adjacentInfo = (Invoke-CheckedDocker run --rm --mount $mount $toolImage osmium fileinfo --json /work/karnataka.osm.pbf) | ConvertFrom-Json
    $provenance += @("Source: $adjacentDownload", "Source SHA-256: $adjacentChecksum", "OSM snapshot: $($adjacentInfo.header.option.osmosis_replication_timestamp)")
}
$provenance += @(
  "OSM data: (c) OpenStreetMap contributors, https://www.openstreetmap.org/copyright",
  "Bounds (west,south,east,north): $bounds", "Built at UTC: $([datetime]::UtcNow.ToString('o'))", "Engine: $image")
$provenance | Set-Content -LiteralPath (Join-Path (Join-Path $work $stage) 'provenance.txt') -Encoding UTF8
Move-Item -LiteralPath (Join-Path $work $stage) -Destination $graph
Write-Output "Chennai routing graph prepared in $graph."
