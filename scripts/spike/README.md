# P0 로그인 연결 스파이크

`fix-login.sh`는 SteamOS에서 넥슨플러그의 소셜 로그인 연결을 점검하는 스파이크다. 제품 코드가 아니다.

## 하는 일

기본:

- Wine prefix의 http/https 브라우저 연결을 따옴표가 있는 Windows 형식으로 바꾼다.
- 로그인 콜백은 사용자가 브라우저에서 복사해 `url` 명령으로 직접 전달한다.
- 전역 URL 핸들러를 등록하지 않는다.

옵션 `--host-handlers`:

- prefix에 `ngm://`, `nexonplug://` 핸들러를 등록한다.
- 호스트에 같은 스킴의 xdg 핸들러를 등록한다.
- 자동 콜백이 편하지만, 전역 스킴 핸들러라는 공격 표면이 생긴다.

## 하지 않는 일

- 넥슨플러그/게임 파일 수정.
- 로그인, OTP, 약관 동의, 설치 UI 자동 조작.
- 24시간 로그인 제한 우회.
- 쿠키/토큰/자격 증명 읽기·저장.
- 문서화되지 않은 실행 인자 사용.

## 요구사항

- Steam Deck, SteamOS Game Mode/Desktop Mode.
- `deck` 사용자. root로 실행하지 않는다.
- Steam에 Proton 10.0, Proton 11.0, Proton Experimental 중 하나와 해당 Steam Linux Runtime 설치.
- 넥슨플러그가 설치된 prefix.
  - 예: `~/.local/share/nexonplug-decky/compatdata`
  - 또는 Steam compatdata 안의 `pfx`
- `xdg-utils` (`xdg-mime`). 없으면 핸들러를 수동 등록해야 한다.

## 실행

Deck Desktop Mode의 Konsole에서:

```bash
cd ~/nexon-plug   # 저장소를 clone한 경로
chmod +x scripts/spike/fix-login.sh
./scripts/spike/fix-login.sh
```

먼저 dry-run으로 경로와 명령을 확인한다. prefix를 못 찾으면 지정한다.

```bash
./scripts/spike/fix-login.sh --prefix ~/.local/share/nexonplug-decky/compatdata
```

적용:

```bash
./scripts/spike/fix-login.sh --apply
```

## 테스트 순서

1. 넥슨플러그를 완전히 종료한다.
2. `--apply`를 실행한다.
3. Game Mode에서 넥슨플러그를 실행한다.
4. 소셜 로그인을 **한 번만** 시도한다.
5. 확인:
   - 브라우저 창이 열렸는가?
   - 브라우저의 최종 주소가 `ngm://`인가?
6. `ngm://` URL을 복사한다. 붙여넣을 때 주변에 다른 텍스트가 섞이지 않게 한다.
7. 다음을 실행하고, 숨김 입력 프롬프트에 URL을 붙여넣는다.

```bash
./scripts/spike/fix-login.sh callback
```

명령행 인자로 URL을 넘기면 셸 히스토리에 토큰이 남을 수 있다. `callback` 모드는 입력을 화면에 표시하지 않고 히스토리에도 남기지 않는다.

8. 넥슨플러그가 로그인 상태가 되었는가?
9. 실패하면 화면의 오류 코드를 기록한다.

`20069` 또는 "24시간 이용 제한"이 뜨면 즉시 중단한다. 소셜 로그인을 반복하지 않는다. 넥슨 ID 로그인 또는 24시간 대기가 안전하다.

## 되돌리기

커스텀 스킴과 호스트 핸들러만 제거한다.

```bash
rm -f ~/.local/share/applications/nexonplug-spike-ngm.desktop
rm -f ~/.local/share/applications/nexonplug-spike-nexonplug.desktop
```

`~/.config/mimeapps.list`에 `x-scheme-handler/ngm=nexonplug-spike-ngm.desktop;` 같은 줄이 남아 있으면 그 줄도 지운다.

prefix의 `ngm`/`nexonplug` 키는 `reg delete`로 제거할 수 있다. 브라우저 연결 수정은 정상적인 Windows 형식이므로 그대로 두는 편이 좋다.

```bash
# prefix에서 실행하는 예시 (Proton/Runtime 경로는 환경에 맞게)
# reg delete "HKLM\Software\Classes\ngm" /f
# reg delete "HKLM\Software\Classes\nexonplug" /f
```

## 보안

- 기본은 전역 URL 핸들러를 등록하지 않는다. 공격 표면을 줄인다.
- `callback` 모드는 URL 입력을 화면에 표시하지 않고 셸 히스토리에도 남기지 않는다.
- `url`/`callback` 모드는 `ngm`/`nexonplug` 스킴만 받고, 길이와 금지 문자를 검사한다.
- URL/토큰을 로그에 남기지 않는다. 스킴과 길이만 남긴다.
- `--host-handlers`는 명시적 opt-in이다. 전역 스킴 핸들러가 생기므로 필요한 경우에만 쓴다.
- 핸들러는 prefix의 공식 NGM/NexonPlug에만 전달한다.
- 클라이언트 파일을 수정하지 않는다.
