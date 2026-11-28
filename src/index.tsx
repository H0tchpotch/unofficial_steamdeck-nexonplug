import { callable, definePlugin } from "@decky/api";
import { ButtonItem, PanelSection, PanelSectionRow, staticClasses } from "@decky/ui";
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

type PreparedLaunch = {
  ok: boolean;
  path?: string;
  dir?: string;
  target?: string;
  startDir?: string;
  configHash?: string;
  proton?: string;
  runtime?: string;
  error?: string;
};

type ShortcutState = {
  appid: number | null;
  configHash: string | null;
};

type CleanupResult = {
  ok: boolean;
  error?: string;
};

const getStatus = callable<[], Status>("get_status");
const getLogTail = callable<[number], string>("get_log_tail");
const prepareLaunch = callable<[], PreparedLaunch>("prepare_launch_script");
const getShortcutState = callable<[], ShortcutState>("get_shortcut_state");
const saveShortcutAppid = callable<[number], boolean>("set_shortcut_appid");
const saveShortcutState = callable<[number, string], boolean>("set_shortcut_state");
const endCallback = callable<[], CleanupResult>("end_callback");

const SHORTCUT_APP_TYPE = 1073741824;

function findShortcuts(target?: string, launchPath?: string): number[] {
  const w = window as any;
  const found: number[] = [];
  const namePattern = /^nexon\s*plug(?:\s+for\s+deck)?$/i;
  for (const app of w.appStore?.allApps ?? []) {
    if (app.app_type !== SHORTCUT_APP_TYPE) continue;
    try {
      const details = w.appDetailsStore?.GetAppDetails(app.appid);
      const exe = (details?.strShortcutExe ?? "").replace(/^"|"$/g, "");
      const launch = details?.strShortcutLaunchOptions ?? "";
      const exactMatch =
        Boolean(target && exe === target) ||
        Boolean(launchPath && launch.includes(launchPath));
      const evidence = `${exe}\n${launch}`.toLowerCase();
      const oldPluginMatch =
        namePattern.test(app.display_name ?? "") &&
        (evidence.includes("nexonplug") ||
          evidence.includes("nexon plug") ||
          evidence.includes("nexonplug-decky"));
      if (exactMatch || oldPluginMatch) found.push(app.appid);
    } catch {
      // appDetailsStore may not be ready yet
    }
  }
  return found;
}

function storeLoaded(): boolean {
  const apps = (window as any).appStore?.allApps;
  return Array.isArray(apps) && apps.length > 0;
}

function hasOverview(appid: number): boolean {
  const w = window as any;
  if (w.appStore?.GetAppOverviewByAppID?.(appid)) return true;
  return (w.appStore?.allApps ?? []).some((app: any) => app.appid === appid);
}

async function waitForStore(maxAttempts = 20): Promise<void> {
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    if (storeLoaded()) return;
    await new Promise((resolve) => setTimeout(resolve, 150));
  }
}

async function removeDuplicateShortcuts(
  target: string,
  launchPath: string,
  keepAppid: number,
): Promise<number> {
  const apps = (window as any).SteamClient?.Apps;
  if (!apps) return 0;
  let removed = 0;
  for (const duplicate of findShortcuts(target, launchPath)) {
    if (duplicate === keepAppid) continue;
    try {
      await apps.RemoveShortcut(duplicate);
      removed += 1;
    } catch {
      // Retry on the next plugin load.
    }
  }
  return removed;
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
let shortcutReady = false;
let cleanupRetryScheduled = false;

async function ensureShortcut(force = false): Promise<string> {
  if (shortcutReady && !force) return "Steam 바로가기 준비됨";
  if (shortcutPromise) return shortcutPromise;
  shortcutReady = false;
  shortcutPromise = (async () => {
    const prepared = await prepareLaunch();
    if (!prepared.ok || !prepared.path || !prepared.target) {
      throw new Error(prepared.error ?? "실행 스크립트를 만들지 못했습니다.");
    }
    if (!prepared.configHash) {
      throw new Error("바로가기 설정 해시를 만들지 못했습니다.");
    }

    const w = window as any;
    const apps = w.SteamClient?.Apps;
    if (!apps) throw new Error("SteamClient API를 사용할 수 없습니다.");

    const saved: ShortcutState = await getShortcutState().catch(() => ({
      appid: null,
      configHash: null,
    }));

    // Fast path: the generated launch setup is unchanged. Do not require
    // appStore to be populated yet; that race created duplicate tiles.
    const savedTileExists = !storeLoaded() || hasOverview(saved.appid ?? 0);
    if (
      !force &&
      saved.appid &&
      saved.configHash === prepared.configHash &&
      savedTileExists
    ) {
      if (storeLoaded()) {
        await removeDuplicateShortcuts(prepared.target, prepared.path, saved.appid);
      } else if (!cleanupRetryScheduled) {
        // Steam store was cold. Re-check once after it populates and remove
        // old tiles without creating a new shortcut.
        cleanupRetryScheduled = true;
        window.setTimeout(() => {
          cleanupRetryScheduled = false;
          void ensureShortcut(true).catch(() => undefined);
        }, 5000);
      }
      shortcutReady = true;
      return "Steam 바로가기 준비됨";
    }

    if (!saved.appid) {
      await waitForStore();
    }

    const matches = findShortcuts(prepared.target, prepared.path);
    let appid = saved.appid;

    // Only discard the saved appid when Steam has loaded and the tile is gone.
    if (appid && storeLoaded() && !hasOverview(appid) && !matches.includes(appid)) {
      appid = null;
    }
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
      await saveShortcutAppid(created).catch(() => undefined);
      await waitForApp(created);
    } else if (saved.appid !== appid) {
      await saveShortcutAppid(appid).catch(() => undefined);
    }

    const removed = await removeDuplicateShortcuts(prepared.target, prepared.path, appid);

    await apps.SetShortcutName(appid, "NexonPlug");
    await apps.SetShortcutExe(appid, prepared.target);
    await apps.SetShortcutStartDir(appid, prepared.startDir ?? "");
    await apps.SetShortcutLaunchOptions(appid, `"${prepared.path}" %command%`);
    try {
      const details = await shortcutDetails(appid);
      if (details) {
        const resolution = details.strResolutionOverride;
        if (!resolution || resolution === "Default" || resolution === "Native") {
          await apps.SetAppResolutionOverride(appid, "1600x1000");
          if (!details.bOverrideInternalResolution) {
            await apps.ToggleOverrideResolutionForInternalDisplay(appid);
          }
        }
      }
    } catch {
      // Resolution override is best-effort; the launcher still runs.
    }
    try {
      await saveShortcutState(appid, prepared.configHash);
    } catch {
      // The shortcut still works for this session; retry on next load.
    }
    shortcutReady = true;
    const suffix = removed > 0 ? `, 중복 ${removed}개 제거` : "";
    return `Steam 라이브러리에 등록됨 (appid ${appid}${suffix})`;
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
  const [shortcutBusy, setShortcutBusy] = useState(false);
  const [shortcutResult, setShortcutResult] = useState("");
  const [cleanupBusy, setCleanupBusy] = useState(false);
  const [cleanupMessage, setCleanupMessage] = useState("");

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

  async function createShortcut() {
    if (shortcutBusy) return;
    setShortcutBusy(true);
    setShortcutResult("");
    try {
      setShortcutResult(await ensureShortcut(true));
    } catch (err) {
      setShortcutResult(err instanceof Error ? err.message : String(err));
    } finally {
      setShortcutBusy(false);
    }
  }

  async function cancelLoginBridge() {
    if (cleanupBusy) return;
    setCleanupBusy(true);
    setCleanupMessage("");
    try {
      const result = await endCallback();
      setCleanupMessage(
        result.ok
          ? "콜백 브리지를 정리했습니다. 넥슨플러그를 종료 후 다시 실행하면 다시 켜집니다."
          : result.error ?? "정리에 실패했습니다.",
      );
    } catch (err) {
      setCleanupMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setCleanupBusy(false);
    }
  }

  useEffect(() => {
    void refresh();
    void ensureShortcut().catch(() => undefined);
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
      : "없음 (런처 실행 중 자동)"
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

      <PanelSection title="로그인 콜백">
        <PanelSectionRow>
          <div style={{ fontSize: 12, lineHeight: 1.4, ...wrap }}>
            넥슨플러그를 실행하면 로그인 콜백이 자동으로 켜지고, 종료하면 꺼집니다. 버튼을
            누르거나 URL을 입력할 필요가 없습니다. 핸들러는 실행 중에만 등록되고 URL/토큰은
            저장하거나 로그에 남기지 않습니다.
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={cleanupBusy}
            onClick={() => void cancelLoginBridge()}
          >
            {cleanupBusy ? "정리 중…" : "로그인 취소/브리지 정리"}
          </ButtonItem>
        </PanelSectionRow>
        {cleanupMessage && (
          <PanelSectionRow>
            <div style={{ fontSize: 12, lineHeight: 1.4, ...wrap }}>{cleanupMessage}</div>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <div style={{ fontSize: 11, lineHeight: 1.35, opacity: 0.75, ...wrap }}>
            보안 주의: ngm:// 스킴은 같은 사용자 계정의 다른 앱이 가로챌 수 있다. 의심스러운
            앱이 설치돼 있으면 자동 콜백을 쓰지 말고 넥슨 ID 로그인을 써라.
          </div>
        </PanelSectionRow>
        <PanelSectionRow>
          <div style={{ fontSize: 11, lineHeight: 1.35, opacity: 0.75, ...wrap }}>
            외부 로그인 사이트가 안 열리거나 오류가 나면: 브라우저를 닫고 이 버튼을 누른 뒤
            넥슨플러그를 종료했다가 다시 실행해라. "24시간 이용 제한" 또는 20069가 뜨면
            재시도하지 말고 넥슨 ID 로그인 또는 24시간 대기를 써라.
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
