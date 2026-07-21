param(
    [Parameter(Mandatory = $true)]
    [string]$HtmlPath,

    [string]$Author = '保安',

    [string]$Digest = '',

    [ValidateSet('all', 'fans', 'off')]
    [string]$CommentMode = 'all',

    [string]$WorkDirectory = '',

    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'

function Assert-WeChatResponse {
    param(
        [Parameter(Mandatory = $true)]$Response,
        [Parameter(Mandatory = $true)][string]$Operation
    )

    if ($null -ne $Response.errcode -and [int]$Response.errcode -ne 0) {
        throw "$Operation failed: errcode=$($Response.errcode), errmsg=$($Response.errmsg)"
    }
}

function Get-SecretEnvironmentValue {
    param([Parameter(Mandatory = $true)][string]$Name)

    foreach ($scope in @('Process', 'User', 'Machine')) {
        $value = [Environment]::GetEnvironmentVariable($Name, $scope)
        if (-not [string]::IsNullOrWhiteSpace($value)) {
            return $value
        }
    }
    return $null
}

function ConvertFrom-HtmlText {
    param([Parameter(Mandatory = $true)][string]$Html)

    $withoutTags = [regex]::Replace($Html, '<[^>]+>', ' ')
    $decoded = [System.Net.WebUtility]::HtmlDecode($withoutTags)
    return ([regex]::Replace($decoded, '\s+', ' ')).Trim()
}

function Get-AutomaticDigest {
    param([Parameter(Mandatory = $true)][string]$ArticleHtml)

    foreach ($paragraph in [regex]::Matches($ArticleHtml, '(?is)<p\b[^>]*>(.*?)</p>')) {
        $text = ConvertFrom-HtmlText -Html $paragraph.Groups[1].Value
        if ($text.Length -ge 20 -and $text -notmatch '^https?://') {
            if ($text.Length -gt 120) {
                return $text.Substring(0, 120)
            }
            return $text
        }
    }
    return ''
}

function Invoke-JsonPost {
    param(
        [Parameter(Mandatory = $true)][System.Net.Http.HttpClient]$Client,
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)]$Body,
        [Parameter(Mandatory = $true)][string]$Operation
    )

    $json = $Body | ConvertTo-Json -Depth 12 -Compress
    $requestContent = [System.Net.Http.StringContent]::new(
        $json,
        [System.Text.Encoding]::UTF8,
        'application/json'
    )
    try {
        $httpResponse = $Client.PostAsync($Uri, $requestContent).GetAwaiter().GetResult()
        $responseText = $httpResponse.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        if (-not $httpResponse.IsSuccessStatusCode) {
            throw "$Operation returned HTTP $([int]$httpResponse.StatusCode): $responseText"
        }
        $response = $responseText | ConvertFrom-Json
        Assert-WeChatResponse -Response $response -Operation $Operation
        return $response
    }
    finally {
        $requestContent.Dispose()
    }
}

function Invoke-MediaUpload {
    param(
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string]$Operation
    )

    $curl = (Get-Command curl.exe -ErrorAction Stop).Source
    $formArgument = 'media=@{0};type=image/jpeg' -f $FilePath
    $responseText = & $curl --silent --show-error --fail-with-body --request POST --form $formArgument $Uri
    if ($LASTEXITCODE -ne 0) {
        throw "$Operation failed with curl exit code ${LASTEXITCODE}: $responseText"
    }
    $response = $responseText | ConvertFrom-Json
    Assert-WeChatResponse -Response $response -Operation $Operation
    return $response
}

function New-UploadImage {
    param(
        [Parameter(Mandatory = $true)][string]$Ffmpeg,
        [Parameter(Mandatory = $true)][byte[]]$SourceBytes,
        [Parameter(Mandatory = $true)][string]$Directory,
        [Parameter(Mandatory = $true)][int]$Number
    )

    $sourcePath = Join-Path $Directory ('image-{0:D2}.source' -f $Number)
    $uploadPath = Join-Path $Directory ('image-{0:D2}.jpg' -f $Number)
    [System.IO.File]::WriteAllBytes($sourcePath, $SourceBytes)

    $attempts = @(
        @{ Width = 1200; Quality = 3 },
        @{ Width = 1050; Quality = 5 },
        @{ Width = 900; Quality = 7 }
    )

    foreach ($attempt in $attempts) {
        $filter = 'scale={0}:-2' -f $attempt.Width
        & $Ffmpeg -y -loglevel error -i $sourcePath -vf $filter -q:v $attempt.Quality $uploadPath
        if ($LASTEXITCODE -ne 0) {
            throw "ffmpeg failed while preparing image $Number."
        }
        if ((Get-Item -LiteralPath $uploadPath).Length -le 1000000) {
            return $uploadPath
        }
    }

    throw "Prepared image $Number is still larger than 1 MB."
}

$resolvedHtmlPath = (Resolve-Path -LiteralPath $HtmlPath).Path
if ([string]::IsNullOrWhiteSpace($WorkDirectory)) {
    $WorkDirectory = Join-Path ([System.IO.Path]::GetTempPath()) ('wechat-draft-upload-' + [Guid]::NewGuid().ToString('N'))
}
$resolvedWorkParent = Split-Path -Parent $WorkDirectory
if (-not [string]::IsNullOrWhiteSpace($resolvedWorkParent)) {
    New-Item -ItemType Directory -Force -Path $resolvedWorkParent | Out-Null
}
New-Item -ItemType Directory -Force -Path $WorkDirectory | Out-Null

$ffmpeg = (Get-Command ffmpeg -ErrorAction Stop).Source
$html = [System.IO.File]::ReadAllText($resolvedHtmlPath)
$articleMatch = [regex]::Match(
    $html,
    '(?is)<article\b[^>]*id=["''](?:wechatArticle|wechat-article)["''][^>]*>(.*?)</article>'
)
if (-not $articleMatch.Success) {
    throw 'Could not find article#wechatArticle (or legacy article#wechat-article) in the HTML file.'
}

$articleHtml = $articleMatch.Groups[1].Value
$titleMatch = [regex]::Match($articleHtml, '(?is)<h1\b[^>]*>(.*?)</h1>')
if (-not $titleMatch.Success) {
    throw 'Could not find the article H1 title.'
}
$title = ConvertFrom-HtmlText -Html $titleMatch.Groups[1].Value

# The API receives the title separately, so remove only the first H1 from the body.
$articleHtml = ([regex]::new('(?is)<h1\b[^>]*>.*?</h1>')).Replace($articleHtml, '', 1)
if ([string]::IsNullOrWhiteSpace($Digest)) {
    $Digest = Get-AutomaticDigest -ArticleHtml $articleHtml
}

$imageMatches = [regex]::Matches(
    $articleHtml,
    '(?is)<img\b[^>]*\bsrc=["''](data:image/(png|jpeg|jpg|webp);base64,([^"'']+))["''][^>]*>'
)
if ($imageMatches.Count -eq 0) {
    throw 'No embedded Base64 article images were found.'
}

$preparedImages = @()
for ($index = 0; $index -lt $imageMatches.Count; $index++) {
    $sourceUri = $imageMatches[$index].Groups[1].Value
    try {
        $sourceBytes = [Convert]::FromBase64String($imageMatches[$index].Groups[3].Value)
    }
    catch {
        throw "Image $($index + 1) contains invalid Base64 data."
    }

    $uploadPath = New-UploadImage -Ffmpeg $ffmpeg -SourceBytes $sourceBytes -Directory $WorkDirectory -Number ($index + 1)
    $preparedImages += [pscustomobject]@{
        Number = $index + 1
        SourceUri = $sourceUri
        UploadPath = $uploadPath
        UploadBytes = (Get-Item -LiteralPath $uploadPath).Length
    }
}

$commentSettings = switch ($CommentMode) {
    'all' { @{ NeedOpen = 1; FansOnly = 0 } }
    'fans' { @{ NeedOpen = 1; FansOnly = 1 } }
    'off' { @{ NeedOpen = 0; FansOnly = 0 } }
}

if ($DryRun) {
    [pscustomobject]@{
        success = $true
        dry_run = $true
        title = $title
        author = $Author
        digest = $Digest
        comment_mode = $CommentMode
        image_count = $preparedImages.Count
        largest_prepared_image_bytes = ($preparedImages | Measure-Object -Property UploadBytes -Maximum).Maximum
        source_unchanged = $true
        work_directory = $WorkDirectory
    } | ConvertTo-Json -Compress
    exit 0
}

$appId = Get-SecretEnvironmentValue -Name 'WECHAT_APP_ID'
$appSecret = Get-SecretEnvironmentValue -Name 'WECHAT_APP_SECRET'
if ([string]::IsNullOrWhiteSpace($appId) -or [string]::IsNullOrWhiteSpace($appSecret)) {
    throw 'WECHAT_APP_ID or WECHAT_APP_SECRET is missing from the Process, User, and Machine environments.'
}

$client = [System.Net.Http.HttpClient]::new()
$client.Timeout = [TimeSpan]::FromMinutes(3)
try {
    $tokenUri = 'https://api.weixin.qq.com/cgi-bin/token?grant_type=client_credential&appid={0}&secret={1}' -f [Uri]::EscapeDataString($appId), [Uri]::EscapeDataString($appSecret)
    $tokenText = $client.GetStringAsync($tokenUri).GetAwaiter().GetResult()
    $tokenResponse = $tokenText | ConvertFrom-Json
    Assert-WeChatResponse -Response $tokenResponse -Operation 'Get access token'
    if ([string]::IsNullOrWhiteSpace($tokenResponse.access_token)) {
        throw 'The access token response did not contain access_token.'
    }
    $accessToken = $tokenResponse.access_token

    $bodyImageUri = 'https://api.weixin.qq.com/cgi-bin/media/uploadimg?access_token={0}' -f [Uri]::EscapeDataString($accessToken)
    foreach ($image in $preparedImages) {
        Write-Output ("Uploading body image {0}/{1} ({2} bytes)..." -f $image.Number, $preparedImages.Count, $image.UploadBytes)
        $uploaded = Invoke-MediaUpload -Uri $bodyImageUri -FilePath $image.UploadPath -Operation ("Upload body image {0}" -f $image.Number)
        if ([string]::IsNullOrWhiteSpace($uploaded.url)) {
            throw "Upload body image $($image.Number) did not return a URL."
        }
        $articleHtml = $articleHtml.Replace($image.SourceUri, $uploaded.url)
    }
    if ($articleHtml -match 'data:image/') {
        throw 'At least one embedded image was not replaced by a WeChat URL.'
    }

    $coverUri = 'https://api.weixin.qq.com/cgi-bin/material/add_material?access_token={0}&type=image' -f [Uri]::EscapeDataString($accessToken)
    Write-Output 'Uploading the first image as permanent cover material...'
    $cover = Invoke-MediaUpload -Uri $coverUri -FilePath $preparedImages[0].UploadPath -Operation 'Upload cover material'
    if ([string]::IsNullOrWhiteSpace($cover.media_id)) {
        throw 'The cover upload response did not contain media_id.'
    }

    $draftBody = [ordered]@{
        articles = @(
            [ordered]@{
                title = $title
                author = $Author
                digest = $Digest
                content = $articleHtml
                thumb_media_id = $cover.media_id
                need_open_comment = $commentSettings.NeedOpen
                only_fans_can_comment = $commentSettings.FansOnly
            }
        )
    }

    $draftUri = 'https://api.weixin.qq.com/cgi-bin/draft/add?access_token={0}' -f [Uri]::EscapeDataString($accessToken)
    Write-Output 'Creating the WeChat draft...'
    $draft = Invoke-JsonPost -Client $client -Uri $draftUri -Body $draftBody -Operation 'Create draft'
    if ([string]::IsNullOrWhiteSpace($draft.media_id)) {
        throw 'The draft response did not contain media_id.'
    }

    $verifyUri = 'https://api.weixin.qq.com/cgi-bin/draft/get?access_token={0}' -f [Uri]::EscapeDataString($accessToken)
    try {
        $verified = Invoke-JsonPost -Client $client -Uri $verifyUri -Body @{ media_id = $draft.media_id } -Operation 'Verify draft'
    }
    catch {
        throw "Draft media_id=$($draft.media_id) was created, but verification failed. Do not retry automatically. $($_.Exception.Message)"
    }
    if ($null -eq $verified.news_item -or $verified.news_item.Count -lt 1) {
        throw "Draft media_id=$($draft.media_id) was created, but verification returned no article. Do not retry automatically."
    }

    $saved = $verified.news_item[0]
    [pscustomobject]@{
        success = $true
        verified = $true
        media_id = $draft.media_id
        title = $saved.title
        author = $saved.author
        need_open_comment = $saved.need_open_comment
        only_fans_can_comment = $saved.only_fans_can_comment
        comment_mode = $CommentMode
        image_count = $preparedImages.Count
        embedded_images_remaining = [regex]::Matches($saved.content, 'data:image/').Count
        content_source_url_set = -not [string]::IsNullOrWhiteSpace($saved.content_source_url)
    } | ConvertTo-Json -Compress
}
finally {
    $client.Dispose()
}
