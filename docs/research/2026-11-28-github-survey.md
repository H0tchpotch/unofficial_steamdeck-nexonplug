# 넥슨플러그 GitHub 저장소 조사 (2026-11-28)

## 목적

Decky 플러그인 설계 전에 넥슨플러그, 아주르 프로밀리아, Wine/Proton 관련 공개 저장소를 조사한다. 코드를 복사하기 위한 조사가 아니라, 이미 검증된 경로와 함정을 확인하기 위한 조사다.

라이선스가 없는 저장소의 코드는 복사하지 않는다. 개념과 검증 결과만 참고한다.

## 조사한 저장소

| 저장소 | 내용 | 라이선스 | 참고할 점 |
|---|---|---|---|
| `sunim87/decky-nexonplug` | Decky Loader용 NexonPlug 설치 플러그인 | 없음 | Steam 바로가기 생성, `%command%` 래퍼, 전용 prefix, 설치 자동화 |
| `XezolesS/linux-nexon-plug` | Linux Bash 스크립트 | 없음 | `umu-launcher`, `pfx -> .` 심링크, `ngm://`/`nexonplug://` 핸들러, 아주르 프로밀리아 실행 확인 |
| `Mccomack/fconline` | FC Online Wine/CrossOver 스파이크 | 없음 | 소셜 로그인 흐름, 브라우저 연결 따옴표 버그, 패키지 수동 설치 |
| `SELCORE/azur-promilia-launcher` | macOS용 아주르 프로밀리아 런처 | MIT | WebView2 109 고정, 소프트웨어 렌더링, URL 핸들러, NGS-X 초기화 확인 |
| `SELCORE/azur-promilia-macos-crossover` | CrossOver 설치 가이드 | MIT | 수동 설치 순서, NGM 필요성, 게임 82GB |
| `dgv7/nx-mac` | macOS 넥슨 게임 런처 | 있음 | URL 라우터, `Nexon Launcher` 서비스 비활성화, NGS 통과 사례 |
| `dspp779/CitrusGate` | macOS `nexonplug://` 핸들러 | 확인 필요 | 단일 인스턴스 URL 전달 |
| `NGSMAPLE/mscw-ngs-grap-research` | NGS/GRAP 분석 | 확인 필요 | 커널 드라이버가 Wine에서 로드되지 않는다는 분석 |

## 핵심 발견

### 1. `-302`는 브라우저 연결 버그일 가능성이 크다

`Mccomack/fconline`의 분석:

1. 넥슨플러그 로그인 페이지가 네이티브 `plug.account.openTpa("google")`를 호출한다.
2. 넥슨플러그가 `HKCR\https\shell\open\command`를 읽어 첫 번째 따옴표 토큰을 실행 파일로 사용한다.
3. Wine 기본값은 `C:\windows\system32\winebrowser.exe -nohome "%1"`이라 실행 파일에 따옴표가 없다.
4. 넥슨플러그는 `"%1"`을 실행 파일로 잘못 선택하고, `ShellExecuteEx`가 `SE_ERR_NOASSOC`(31)을 반환한다.
5. 로그인 페이지는 브라우저 열기에 실패하고, 콜백이 오지 않는다.

수정:

```reg
HKLM\Software\Classes\http\shell\open\command
  = "C:\windows\system32\winebrowser.exe" -nohome "%1"
HKLM\Software\Classes\https\shell\open\command
  = "C:\windows\system32\winebrowser.exe" -nohome "%1"
```

따옴표가 핵심이다. 이 수정으로 Wine의 `winebrowser`가 호스트 브라우저를 열 수 있다.

### 2. 소셜 로그인 콜백은 `ngm://`와 `nexonplug://`로 돌아온다

- 한국 넥슨플러그: 로그인 완료 후 `ngm://...`로 리디렉션. NGM이 받아서 넥슨플러그에 전달.
- 일본 넥슨플러그: `nexonplug://...`를 넥슨플러그가 직접 받음.

Windows에서는 설치 프로그램이 이 프로토콜 연결을 등록한다. Wine에서는 직접 등록해야 한다.

```reg
HKLM\Software\Classes\ngm
  URL Protocol = ""
  shell\open\command = "C:\ProgramData\Nexon\NGM\NGM.exe" "%1"

HKLM\Software\Classes\nexonplug
  URL Protocol = ""
  shell\open\command = "C:\Nexon\NexonPlug\NexonPlug.exe" "%1" <GL_FLAGS>
```

리눅스 호스트 브라우저에서 `ngm://`를 열려면 호스트 쪽에도 핸들러가 필요하다. `XezolesS/linux-nexon-plug`는 `.desktop` 파일로 `x-scheme-handler/ngm`과 `x-scheme-handler/nexonplug`를 등록하고, `proton run %u`로 prefix에 전달한다.

### 3. 최신 설치 프로그램 UI는 Wine에서 깨진다

`Install_NexonPlug.exe`는 mshtml 기반 웹 UI다. Wine의 mshtml이 `Node.localName`을 구현하지 않아 preact 렌더가 실패하고 창이 하얗게 남는다.

대안:

- `Install_NGM.exe`(구형 설치 프로그램)를 사용한다. `sunim87/decky-nexonplug`와 `XezolesS/linux-nexon-plug`가 이 방법을 쓴다.
- 또는 공식 패키지 `https://platform.nexon.com/NexonPlug/Install/InstallData/65538.z00`(ZIP)을 풀고 레지스트리를 직접 쓴다. `Mccomack/fconline`, `SELCORE`가 이 방법을 쓴다.

수동 설치에 필요한 레지스트리:

```reg
HKLM\Software\Nexon\NexonPlug
  Executable = C:\Nexon\NexonPlug\NexonPlug.exe
  RootPath   = C:\Nexon\NexonPlug
```

NGM은 `C:\ProgramData\Nexon\NGM`에 두고, `NGM.exe`, `NGM64.exe`, `SIG.exe`가 필요하다.

### 4. NGM에는 WebView2 109가 필요할 수 있다

`SELCORE`는 WebView2 최신 버전이 Wine에서 잘 동작하지 않아, 설치하는 동안 Windows 버전을 7로 속여 109 버전을 받고 자동 업데이트를 끈다. NGM 화면이 검게 나오면 이 경로를 확인해야 한다.

### 5. 넥슨플러그 CEF 렌더링 플래그

macOS/Wine에서 검은 화면을 피하는 플래그:

```text
--use-gl=swiftshader --use-angle=swiftshader --in-process-gpu
```

다른 사례:

```text
--disable-gpu --disable-gpu-compositing --in-process-gpu --no-sandbox
```

Linux/Proton에서는 GPU 렌더링이 정상일 수도 있으므로, 기본은 그대로 두고 검은 화면일 때만 소프트웨어 렌더링으로 전환한다.

### 6. 게임 실행은 넥슨플러그 인자로 가능하다

`SELCORE/azur-promilia-launcher`는 아주르 프로밀리아 게임 코드 `2887`을 사용한다.

```text
NexonPlug.exe -gamecode:2887 -launchgame
```

이미 넥슨플러그가 켜져 있으면 두 번째 실행의 인자로 게임이 실행된다. 게임 exe를 직접 실행하는 것보다 공식 경로에 가깝고, 인증 상태를 유지하기 쉽다.

### 7. `Nexon Launcher` 서비스는 Wine에서 켜지지 않는다

NGM이 `Nexon Launcher` 서비스를 시작하려고 기다리다가 게임 실행 실패 팝업을 띄울 수 있다. `SELCORE`는 레지스트리에서 서비스를 비활성화해 이 문제를 피한다.

```reg
HKLM\System\CurrentControlSet\Services\Nexon Launcher
  Start = 4
```

### 8. Proton/umu용 `pfx -> .` 심링크

`XezolesS/linux-nexon-plug`는 Wine prefix 경로 안에 `pfx` 심링크를 만든다.

```bash
ln -s "." "$PREFIX_PATH/pfx"
```

Proton이 `STEAM_COMPAT_DATA_PATH/pfx`를 기대하기 때문이다.

### 9. NGS는 게임 실행을 막지 않을 수 있다

- `XezolesS/linux-nexon-plug`는 Arch Linux + DW-Proton 11에서 아주르 프로밀리아 정상 작동을 확인했다.
- `SELCORE`는 macOS Wine에서 NGS-X 초기화 성공과 게임 실행을 확인했다.
- 넥슨플러그 패키지에는 `BlackCat64.sys` NGS 커널 드라이버가 들어 있지만, 실제 게임 실행에서 이 드라이버가 필수인지 여부는 별개다.

따라서 NGS는 "확정 차단"이 아니라 "검증 필요 리스크"로 둔다. 게임 실행 테스트에서 확인한다.

### 10. 저장 공간

- 설치 전 요구 공간: 약 162GB.
- 실제 설치 크기: 약 82GB.

64GB Deck은 사실상 불가능하고, 256GB Deck도 내부 저장소만으로는 빠듯하다. SD 카드나 외부 저장소 경로가 필요하다.

## 설계에 반영할 것

1. **설치**: 최신 `Install_NexonPlug.exe` 대신 `Install_NGM.exe` 또는 공식 패키지 수동 설치.
2. **prefix**: 전용 prefix를 만들고 `pfx -> .` 심링크를 추가.
3. **실행**: `launch.sh` 래퍼를 Steam 바로가기 실행 옵션에 `"<wrapper>" %command%`로 연결. Steam의 Proton과 Runtime을 그대로 사용.
4. **로그인**: prefix의 http/https 브라우저 연결을 따옴표로 고치고, `ngm://`/`nexonplug://` 핸들러를 prefix와 호스트 양쪽에 등록.
5. **게임 실행**: `NexonPlug.exe -gamecode:2887 -launchgame`.
6. **렌더링**: 검은 화면이면 CEF 소프트웨어 렌더링 플래그 추가.
7. **WebView2**: NGM 화면이 깨지면 109 버전 고정 검토.
8. **서비스**: `Nexon Launcher` 서비스 비활성화 검토.
9. **보안**: URL 핸들러는 스킴·길이·문자 검증, 토큰 로그 금지, 쿠키/세션 저장 금지.

## 라이선스 주의

- `sunim87/decky-nexonplug`, `XezolesS/linux-nexon-plug`, `Mccomack/fconline`은 라이선스 파일이 없다. 코드를 복사하면 안 된다.
- `SELCORE/azur-promilia-launcher`, `SELCORE/azur-promilia-macos-crossover`, `dgv7/nx-mac`은 라이선스가 있다. MIT 조건을 지키면 참고·재사용이 가능하다.
- 이 프로젝트는 개념과 검증 결과만 참고하고, 코드는 독립적으로 작성한다.
