import { callable, definePlugin } from "@decky/api";
import { ButtonItem, PanelSection, PanelSectionRow, TextField, staticClasses } from "@decky/ui";
import { useEffect, useState } from "react";
import { FaPlug } from "react-icons/fa";

type ComponentStatus = {
  name: string;
  path: string;
};

type Status = {
  home: string;
  data_dir: string;
  prefix: string | null;
  nexon_plug_installed: boolean;
  steam_root: string | null;
  proton: ComponentStatus | null;
  runtime: ComponentStatus | null;
  browser: {
    xdg_open: boolean;
    binaries: string[];
  };
  host_handlers: string[];
  logs_dir: string;
};

type CallbackResult = {
  ok: boolean;
  error?: string;
  redacted?: string;
};

type PreparedLaunch = {
  ok: boolean;
  path?: string;
  dir?: string;
  target?: string;
  startDir?: string;
  proton?: string;
  runtime?: string;
  error?: string;
};

type BridgeResult = {
  ok: boolean;
  error?: string;
  expires_at?: number;
  handler?: string;
};

type BridgeStatus = {
  active: boolean;
  expires_at: number | null;
};

const getStatus = callable<[], Status>("get_status");
const getLogTail = callable<[number], string>("get_log_tail");
const submitCallback = callable<[string], CallbackResult>("submit_callback");
const prepareLaunch = callable<[], PreparedLaunch>("prepare_launch_script");
const getSavedShortcutAppid = callable<[], number | null>("get_shortcut_appid");
const saveShortcutAppid = callable<[number], boolean>("set_shortcut_appid");
const beginCallback = callable<[], BridgeResult>("begin_callback");
const endCallback = callable<[], BridgeResult>("end_callback");
const getCallbackStatus = callable<[], BridgeStatus>("callback_status");

const SHORTCUT_APP_TYPE = 1073741824;

function findShortcuts(name: string, target?: string): number[] {
  const w = window as any;
  const found: number[] = [];
  for (const app of w.appStore?.allApps ?? []) {
    if (app.app_type !== SHORTCUT_APP_TYPE) continue;
    if (app.display_name === name) {
      found.push(app.appid);
      continue;
    }
    if (target) {
      try {
        const details = w.appDetailsStore?.GetAppDetails(app.appid);
        const exe = (details?.strShortcutExe ?? "").replace(/^"|"$/g, "");
        if (exe === target) found.push(app.appid);
      } catch {
        // appDetailsStore may not be ready yet
      }
    }
  }
  return found;
}

async function waitForApp(appid: number): Promise<void> {
  const w = window as any;
  for (let attempt = 0; attempt < 20; attempt++) {
    if (w.appStore?.GetAppOverviewByAppID?.(appid)) return;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
}

function shortcutDetails(appid: number): Promise<any> {
  const apps = (window as any).SteamClient?.Apps;
  return new Promise((resolve) => {
    if (!apps?.RegisterForAppDetails) {
      resolve(undefined);
      return;
    }
    let registration: any;
    const timer = setTimeout(() => {
      registration?.unregister?.();
      resolve(undefined);
    }, 2500);
    registration = apps.RegisterForAppDetails(appid, (details: any) => {
      clearTimeout(timer);
      queueMicrotask(() => registration?.unregister?.());
      resolve(details);
    });
  });
}

let shortcutPromise: Promise<string> | null = null;

async function ensureShortcut(): Promise<string> {
  if (shortcutPromise) return shortcutPromise;
  shortcutPromise = (async () => {
    const prepared = await prepareLaunch();
    if (!prepared.ok || !prepared.path || !prepared.target) {
      throw new Error(prepared.error ?? "실행 스크립트를 만들지 못했습니다.");
    }
    const w = window as any;
    const apps = w.SteamClient?.Apps;
    if (!apps) throw new Error("SteamClient API를 사용할 수 없습니다.");

    let appid = await getSavedShortcutAppid().catch(() => null);
    if (appid && w.appStore && !w.appStore.GetAppOverviewByAppID?.(appid)) {
      appid = null;
    }

    const matches = findShortcuts("NexonPlug", prepared.target);
    if (appid && !matches.includes(appid)) matches.push(appid);
    if (!appid && matches.length > 0) appid = matches[0];

    if (!appid) {
      const created: number = await apps.AddShortcut(
        "NexonPlug",
        prepared.target,
        prepared.startDir ?? "",
        "",
      );
      if (!Number.isInteger(created) || created === 0) {
        throw new Error("Steam이 바로가기를 만들지 못했습니다.");
      }
      appid = created;
      await waitForApp(created);
    }

    for (const duplicate of matches) {
      if (duplicate === appid) continue;
      try {
        await apps.RemoveShortcut(duplicate);
      } catch {
        // Ignore a stale duplicate; the managed appid stays valid.
      }
    }

    await apps.SetShortcutName(appid, "NexonPlug");
    await apps.SetShortcutExe(appid, prepared.target);
    await apps.SetShortcutStartDir(appid, prepared.startDir ?? "");
    await apps.SetShortcutLaunchOptions(appid, `"${prepared.path}" %command%`);
    try {
      const details = await shortcutDetails(appid);
      const resolution = details?.strResolutionOverride;
      if (!resolution || resolution === "Default" || resolution === "Native") {
        await apps.SetAppResolutionOverride(appid, "1600x1000");
        if (!details?.bOverrideInternalResolution) {
          await apps.ToggleOverrideResolutionForInternalDisplay(appid);
        }
      }
    } catch {
      // Resolution override is best-effort; the launcher still runs.
    }
    try {
      await saveShortcutAppid(appid);
    } catch {
      // The shortcut still works for this session; retry on next load.
    }
    return `Steam 라이브러리에 등록됨 (appid ${appid})`;
  })().finally(() => {
    shortcutPromise = null;
  });
  return shortcutPromise;
}

const wrap = { overflowWrap: "anywhere" } as const;

function StatusRow({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: "flex", gap: 8, justifyContent: "space-between", ...wrap }}>
      <span style={{ opacity: 0.75 }}>{label}</span>
      <span style={{ textAlign: "right", ...wrap }}>{value}</span>
    </div>
  );
}

function Content() {
  const [status, setStatus] = useState<Status | null>(null);
  const [log, setLog] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [callbackUrl, setCallbackUrl] = useState("");
  const [callbackBusy, setCallbackBusy] = useState(false);
  const [callbackResult, setCallbackResult] = useState<CallbackResult | null>(null);
  const [shortcutBusy, setShortcutBusy] = useState(false);
  const [shortcutResult, setShortcutResult] = useState("");
  const [bridge, setBridge] = useState<BridgeStatus | null>(null);
  const [bridgeBusy, setBridgeBusy] = useState(false);
  const [bridgeMessage, setBridgeMessage] = useState("");

  async function refresh() {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      setStatus(await getStatus());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function refreshLog() {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      setLog(await getLogTail(30));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function refreshBridge() {
    try {
      setBridge(await getCallbackStatus());
    } catch {
      setBridge(null);
    }
  }

  async function enableBridge() {
    if (bridgeBusy) return;
    setBridgeBusy(true);
    setBridgeMessage("");
    try {
      const result = await beginCallback();
      if (!result.ok) throw new Error(result.error ?? "자동 콜백을 켜지 못했습니다.");
      setBridge({ active: true, expires_at: result.expires_at ?? null });
      setBridgeMessage("자동 콜백이 켜졌습니다. 넥슨플러그에서 로그인하세요.");
    } catch (err) {
      setBridgeMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setBridgeBusy(false);
    }
  }

  async function disableBridge() {
    if (bridgeBusy) return;
    setBridgeBusy(true);
    setBridgeMessage("");
    try {
      await endCallback();
      setBridge({ active: false, expires_at: null });
      setBridgeMessage("자동 콜백을 껐습니다.");
    } catch (err) {
      setBridgeMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setBridgeBusy(false);
    }
  }

  async function deliverCallback() {
    const value = callbackUrl.trim();
    if (!value || callbackBusy) return;
    setCallbackBusy(true);
    setCallbackResult(null);
    try {
      const result = await submitCallback(value);
      setCallbackResult(result);
      if (result.ok) setCallbackUrl("");
    } catch (err) {
      setCallbackResult({
        ok: false,
        error: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setCallbackBusy(false);
    }
  }

  async function createShortcut() {
    if (shortcutBusy) return;
    setShortcutBusy(true);
    setShortcutResult("");
    try {
      setShortcutResult(await ensureShortcut());
    } catch (err) {
      setShortcutResult(err instanceof Error ? err.message : String(err));
    } finally {
      setShortcutBusy(false);
    }
  }

  useEffect(() => {
    void refresh();
    void refreshBridge();
    void ensureShortcut().catch(() => undefined);
    const timer = setInterval(() => void refreshBridge(), 10000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const proton = status?.proton ? status.proton.name : "찾지 못함";
  const runtime = status?.runtime ? status.runtime.name : "찾지 못함";
  const browser = status
    ? [status.browser.xdg_open ? "xdg-open" : null, ...status.browser.binaries]
        .filter(Boolean)
        .join(", ") || "찾지 못함"
    : "확인 중";
  const handlers = status
    ? status.host_handlers.length > 0
      ? `${status.host_handlers.length}개`
      : "없음 (기본 수동 콜백)"
    : "확인 중";

  return (
    <>
      <PanelSection title="P1 진단">
        <PanelSectionRow>
          <StatusRow
            label="넥슨플러그"
            value={status?.nexon_plug_installed ? "설치됨" : "찾지 못함"}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <StatusRow label="prefix" value={status?.prefix ?? "찾지 못함"} />
        </PanelSectionRow>
        <PanelSectionRow>
          <StatusRow label="Proton" value={proton} />
        </PanelSectionRow>
        <PanelSectionRow>
          <StatusRow label="런타임" value={runtime} />
        </PanelSectionRow>
        <PanelSectionRow>
          <StatusRow label="브라우저" value={browser} />
        </PanelSectionRow>
        <PanelSectionRow>
          <StatusRow label="호스트 핸들러" value={handlers} />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => void refresh()}>
            상태 새로고침
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="Steam 바로가기">
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={shortcutBusy}
            onClick={() => void createShortcut()}
          >
            {shortcutBusy ? "처리 중…" : "바로가기 정리/다시 만들기"}
          </ButtonItem>
        </PanelSectionRow>
        {shortcutResult && (
          <PanelSectionRow>
            <div style={{ fontSize: 12, lineHeight: 1.4, ...wrap }}>{shortcutResult}</div>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <div style={{ fontSize: 11, lineHeight: 1.35, opacity: 0.75, ...wrap }}>
            기존 NexonPlug 타일을 재사용합니다. 중복 타일은 자동으로 제거합니다.
          </div>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="자동 로그인 콜백">
        <PanelSectionRow>
          <div style={{ fontSize: 12, lineHeight: 1.4, ...wrap }}>
            브라우저가 <code>ngm://</code>로 돌아오면 자동으로 공식 런처에 전달합니다.
            로그인 동안만 10분간 활성화됩니다.
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <StatusRow
            label="상태"
            value={bridge?.active ? "활성 (10분 제한)" : "꺼짐"}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={bridgeBusy || Boolean(bridge?.active)}
            onClick={() => void enableBridge()}
          >
            {bridgeBusy ? "처리 중…" : "자동 콜백 켜기"}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={bridgeBusy || !bridge?.active}
            onClick={() => void disableBridge()}
          >
            자동 콜백 끄기
          </ButtonItem>
        </PanelSectionRow>
        {bridgeMessage && (
          <PanelSectionRow>
            <div style={{ fontSize: 12, lineHeight: 1.4, ...wrap }}>{bridgeMessage}</div>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <div style={{ fontSize: 11, lineHeight: 1.35, opacity: 0.75, ...wrap }}>
            핸들러는 로그인 동안만 등록되고 만료 후 동작하지 않습니다. URL/토큰은 저장하거나
            로그에 남기지 않습니다.
          </div>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="수동 로그인 콜백 (fallback)">
        <PanelSectionRow>
          <TextField
            label="ngm:// URL"
            description="브라우저에서 복사한 최종 URL. 저장하거나 로그에 남기지 않습니다. 넥슨플러그가 실행 중일 때만 전달하세요."
            value={callbackUrl}
            onChange={(event) => setCallbackUrl(event.target.value)}
            bIsPassword
            bShowClearAction
            disabled={callbackBusy}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={callbackBusy || !callbackUrl.trim()}
            onClick={() => void deliverCallback()}
          >
            {callbackBusy ? "전달 중…" : "콜백 전달"}
          </ButtonItem>
        </PanelSectionRow>
        {callbackResult && (
          <PanelSectionRow>
            <div style={{ fontSize: 12, lineHeight: 1.4, ...wrap }}>
              {callbackResult.ok
                ? `전달됨: ${callbackResult.redacted ?? ""}`
                : `실패: ${callbackResult.error ?? "알 수 없는 오류"}`}
            </div>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <div style={{ fontSize: 11, lineHeight: 1.35, opacity: 0.75, ...wrap }}>
            "24시간 이용 제한" 또는 20069가 뜨면 재시도하지 마세요. 넥슨 ID 로그인 또는
            24시간 대기가 안전합니다.
          </div>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title="로그">
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={() => void refreshLog()}>
            최근 로그 30줄
          </ButtonItem>
        </PanelSectionRow>
        {log && (
          <PanelSectionRow>
            <pre
              style={{
                whiteSpace: "pre-wrap",
                fontSize: 11,
                lineHeight: 1.35,
                maxHeight: 220,
                overflow: "auto",
                margin: 0,
                ...wrap,
              }}
            >
              {log}
            </pre>
          </PanelSectionRow>
        )}
      </PanelSection>

      <PanelSection title="안내">
        <PanelSectionRow>
          <div style={{ fontSize: 12, lineHeight: 1.4, ...wrap }}>
            클라이언트를 수정하지 않습니다. 로그인은 공식 브라우저에서 직접 하고, 콜백 URL은
            저장하지 않습니다. 자동 로그인·보안 우회·안티치트 우회는 지원하지 않습니다.
          </div>
        </PanelSectionRow>
      </PanelSection>

      {error && (
        <PanelSection title="오류">
          <PanelSectionRow>
            <div style={{ ...wrap }}>{error}</div>
          </PanelSectionRow>
        </PanelSection>
      )}
    </>
  );
}

export default definePlugin(() => {
  void ensureShortcut().catch((err) => {
    console.warn("NexonPlug shortcut setup:", err);
  });

  return {
    name: "Nexon Plug for Deck",
    titleView: <div className={staticClasses.Title}>Nexon Plug for Deck</div>,
    content: <Content />,
    icon: <FaPlug />,
  };
});
