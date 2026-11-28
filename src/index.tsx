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

const getStatus = callable<[], Status>("get_status");
const getLogTail = callable<[number], string>("get_log_tail");
const submitCallback = callable<[string], CallbackResult>("submit_callback");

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

  useEffect(() => {
    void refresh();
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

      <PanelSection title="로그인 콜백">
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

export default definePlugin(() => ({
  name: "Nexon Plug for Deck",
  titleView: <div className={staticClasses.Title}>Nexon Plug for Deck</div>,
  content: <Content />,
  icon: <FaPlug />,
}));
