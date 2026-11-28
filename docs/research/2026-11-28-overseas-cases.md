# 넥슨플러그·아주르 프로밀리아 해외 사례 조사 (2026-11-28)

## 결론

한국 Nexon Plug + 네이버 소셜 로그인 + SteamOS 조합의 **완전한 공개 성공 사례는 아직 확인되지 않았다.**

가장 가까운 사례는 다음 두 가지다.

- macOS Wine/CrossOver에서 넥슨플러그와 아주르 프로밀리아를 실행하고, 호스트 브라우저 로그인 콜백(`ngm://`)까지 연결한 사례.
- Linux Arch + DW-Proton에서 아주르 프로밀리아를 실행하고, `ngm://`/`nexonplug://` 데스크톱 핸들러를 등록한 사례.

두 사례 모두 `-302`의 원인 후보를 뒷받침한다.

- Wine의 기본 브라우저 연결에 따옴표가 없어 넥슨플러그가 브라우저를 제대로 실행하지 못한다.
- 로그인 콜백 `ngm://` 또는 `nexonplug://`를 받을 핸들러가 없으면 `ERR_UNKNOWN_URL_SCHEME`(-302)가 된다.

## 사례 목록

| 사례 | 환경 | 게임/서버 | 로그인 | 확인 상태 |
|---|---|---|---|---|
| `SELCORE/azur-promilia-launcher` | macOS Wine + DXMT | 아주르 프로밀리아 KR | 넥슨 ID, 브라우저 로그인 | 게임 실행 성공, `ngm://` 콜백 수정 |
| `SELCORE/azur-promilia-macos-crossover` | macOS CrossOver | 아주르 프로밀리아 KR | 넥슨 ID | 설치·다운로드·게임 실행 성공 |
| `Mccomack/fconline` | macOS Wine/CrossOver | FC Online KR | 구글/소셜 | 로그인 흐름 분석, 브라우저 연결 버그 수정 |
| `XezolesS/linux-nexon-plug` | Arch Linux + DW-Proton 11 | 아주르 프로밀리아 KR | 명시 없음 | 게임 실행 성공, URL 핸들러 등록 |
| `sunim87/decky-nexonplug` | SteamOS Decky | Nexon Plug KR | 명시 없음 | 설치·실행 자동화, 소셜 로그인 핸들러 없음 |
| `r/linux_gaming` Azur Promilia 글 | CachyOS | 아주르 프로밀리아 JP | JP 런처 | 게임 실행 성공 주장 |
| `puji4810/azur-sdk-qt` + AUR | Arch Linux + dwproton | 아주르 프로밀리아 JP/CN | Qt SDK 브리지 | 게임 실행 성공 주장, KR/Nexon 아님 |
| `Lutris` Nexon Plug 설치 스크립트 | Lutris Wine | Nexon Plug KR | 명시 없음 | KartRider Drift만 테스트 |
| `NonSteamLaunchers` #620 | SteamOS | Nexon Plug KR | 명시 없음 | 설치 실패, 파일 복사로 부분 동작 |
| DCInside 스팀덱 갤러리 | SteamOS | Nexon Plug KR | 구글 연동 | 보안 문제로 로그인 실패 보고 |

## 주요 사례 상세

### 1. SELCORE macOS 런처

- URL: `https://github.com/SELCORE/azur-promilia-launcher`
- 라이선스: MIT
- 환경: Apple Silicon macOS, Wine 11 + DXMT
- 확인된 것:
  - 넥슨플러그 설치·실행.
  - 넥슨 ID 로그인.
  - 게임 다운로드 약 82GB.
  - 게임 실행, NGS-X 초기화 성공.
  - 브라우저 로그인 후 `ngm://` 콜백을 런처가 받아 NGM에 전달.
- 핵심 설정:
  - WebView2 109 고정.
  - CEF 소프트웨어 렌더링: `--use-gl=swiftshader --use-angle=swiftshader --in-process-gpu`.
  - `NexonPlug.exe -gamecode:2887 -launchgame`.
  - `Nexon Launcher` 서비스 비활성화.
  - URL/토큰을 로그에 남기지 않음.

### 2. fconline 소셜 로그인 분석

- URL: `https://github.com/Mccomack/fconline`
- 문서: `docs/nexonplug-social-login.md`
- 확인된 것:
  - 로그인 페이지 JS가 `plug.account.openTpa("google")`를 호출.
  - 넥슨플러그가 기본 브라우저 명령을 읽어 브라우저를 실행.
  - 로그인 완료 후 `login.nexon.com`이 `ngm://`로 리디렉션.
  - `ngm://` 핸들러가 NGM에 URL을 전달.
- 고친 문제:
  - Wine 기본 브라우저 명령에 따옴표가 없어 `ShellExecuteEx(file="%1")` 실패.
  - 수정: `"C:\windows\system32\winebrowser.exe" -nohome "%1"`.
  - macOS에는 `ngm://`/`nexonplug://` 핸들러 앱이 없어 직접 등록.
- 한계:
  - 실제 자격 증명으로 로그인 완료까지는 확인하지 않음.

### 3. XezolesS Linux 스크립트

- URL: `https://github.com/XezolesS/linux-nexon-plug`
- 환경: Arch Linux, KDE Wayland, DW-Proton 11.0-17, `umu-launcher`
- 확인된 것:
  - 아주르 프로밀리아 정상 작동.
  - `pfx -> .` 심링크.
  - `ngm://`, `nexonplug://` 데스크톱 핸들러 등록.
  - `NGM.exe "ngm://launch/" -mode:pluglaunch`로 런처 설치/실행.
- 한계:
  - 소셜 로그인 성공 여부는 문서에 명시되지 않음.
  - 라이선스 없음.

### 4. r/linux_gaming Azur Promilia 글

- URL: `https://www.reddit.com/r/linux_gaming/comments/1y6guec/`
- 환경: CachyOS
- 주장:
  - `AZUPRO_JP_Gamelauncher.exe`를 비Steam 게임으로 추가.
  - JP 런처 설치 후 게임 실행.
- 한계:
  - JP 서버 사례. KR Nexon Plug + 네이버 로그인과 다르다.
  - Reddit 직접 접근이 차단되어 전문 확인은 못 했다.

### 5. azur-sdk-qt / AUR Linux 런처

- URL: `https://github.com/puji4810/azur-sdk-qt`
- AUR: `azur-promilia-launcher`, `dwproton-azur-patch`
- 환경: Arch Linux, DW-Proton, Qt/PyQt6 SDK 브리지
- 특징:
  - JP/CN 클라이언트의 SDK 로그인 창을 Linux에서 띄우는 브리지.
  - `dwproton-azur-patch`는 Qt/CEF 창의 렌더링과 입력을 위해 Wine 드라이버를 패치.
- 한계:
  - KR Nexon Plug 경로가 아니다.
  - 서드파티 SDK 브리지는 보안·약관 리스크가 있다.

### 6. Lutris Nexon Plug 설치 스크립트

- URL: `https://lutris.net/games/install/37944/view`
- 방식:
  1. Wine prefix 생성.
  2. `Install_NGM.exe` 실행.
  3. `NGM.exe ngm://launch/ -mode:pluglaunch` 실행.
  4. `NexonPlug.exe`를 게임 exe로 등록.
- 한계:
  - KartRider Drift만 테스트.
  - 로그인·소셜 콜백은 다루지 않음.

### 7. NonSteamLaunchers #620

- URL: `https://github.com/moraroy/NonSteamLaunchers-On-Steam-Deck/issues/620`
- 내용:
  - 최신 `Install_NexonPlug.exe`는 Proton에서 초기 웹뷰를 못 띄운다.
  - Windows에서 설치한 `C:\Nexon\NexonPlug`와 `C:\ProgramData\Nexon` 파일을 복사하면 부분 동작.
  - 게임 설치는 여전히 불명확한 오류.
- 의미:
  - 수동 파일 배치가 설치 프로그램보다 안정적일 수 있다.

### 8. DCInside 스팀덱 갤러리

- URL: `https://m.dcinside.com/board/steamdeck/138555`
- 내용:
  - 구글 연동 로그인은 보안 문제로 실패.
  - 넥슨 계정 로그인만 가능하다는 보고.
- 의미:
  - 소셜 로그인이 로컬 브라우저 문제만이 아니라 **넥슨 계정 보안 정책**으로 막힐 수 있다.
  - 네이버 로그인도 같은 제한을 받을 가능성이 있다.
  - 최후 폴백은 넥슨 ID 로그인 또는 Windows/스트리밍.

## 설계에 주는 결론

1. `-302`는 브라우저 연결 따옴표 버그와 `ngm://` 핸들러 누락을 먼저 고친다.
2. 둘을 고쳐도 넥슨 보안 정책이 소셜 로그인을 막을 수 있다. 이 경우 넥슨 ID 로그인 또는 Windows/스트리밍 폴백을 안내한다.
3. KR Nexon Plug + 네이버 로그인 + SteamOS는 공개적으로 미해결 영역이다. 새 구현의 차별점이 있다.
4. 게임 실행 자체는 Linux/macOS에서 성공 사례가 있으므로, `-302`만 뚫리면 가능성이 있다.
5. 보안상 소셜 로그인을 자동화하지 않는다. 호스트 브라우저와 공식 URL 핸들러까지만 담당한다.

## 참고 URL

- `https://github.com/SELCORE/azur-promilia-launcher`
- `https://github.com/SELCORE/azur-promilia-macos-crossover`
- `https://github.com/Mccomack/fconline/blob/main/docs/nexonplug-social-login.md`
- `https://github.com/XezolesS/linux-nexon-plug`
- `https://github.com/sunim87/decky-nexonplug`
- `https://github.com/puji4810/azur-sdk-qt`
- `https://aur.archlinux.org/packages/azur-promilia-launcher`
- `https://aur.archlinux.org/packages/dwproton-azur-patch`
- `https://lutris.net/games/install/37944/view`
- `https://github.com/moraroy/NonSteamLaunchers-On-Steam-Deck/issues/620`
- `https://www.reddit.com/r/linux_gaming/comments/1y6guec/`
- `https://www.reddit.com/r/AzurPromilia/comments/1y6gt7n/`
- `https://m.dcinside.com/board/steamdeck/138555`
- `https://hittheworld.nexon.com/news/view/2649902`
