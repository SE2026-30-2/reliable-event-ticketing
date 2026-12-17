import { useCallback, useEffect, useRef, useState } from 'react';
import Header from '../../components/layout/Header';
import Footer from '../../components/layout/Footer';
import { MAX_QR_LENGTH, UNRESOLVED_MESSAGE, fetchRecent, fetchSession, newScanAttempt, purgeLegacyStoredKey, submitAttempt } from '../../services/checkinService';
import { outcomes } from '../../services/checkinCrypto';
import CameraScanner from './CameraScanner';
import { useOfflineScanner, UNSUPPORTED as OFFLINE_UNSUPPORTED } from './useOfflineScanner';
import './checkin.css';

const time = (value) => value ? new Date(value).toLocaleTimeString('vi-VN') : '';
const shortId = (id) => id ? `…${String(id).slice(-8)}` : 'Không xác định';

function Feedback({ result }) {
  const [title, description, tone] = outcomes[result?.outcome] || (result ? ['TỪ CHỐI', 'Máy chủ trả về trạng thái chưa được hỗ trợ.', 'danger'] : ['SẴN SÀNG SOÁT VÉ', 'Quét mã QR để kiểm tra vé vào cổng', 'idle']);
  return <section className={`ci-feedback ${tone}`} aria-live="polite" aria-atomic="true" data-testid="scan-feedback" data-outcome={result?.outcome || 'IDLE'}>
    <div className="ci-result-symbol">{tone === 'success' ? '✓' : tone === 'danger' ? '×' : tone === 'warning' ? '!' : '⌁'}</div>
    <h2>{title}</h2><p>{description}</p>
    {result && <dl>
      {result.eventName && <div><dt>Tên sự kiện</dt><dd>{result.eventName}</dd></div>}
      {result.holderName && <div><dt>Họ và tên</dt><dd>{result.holderName}</dd></div>}
      {result.ticketTypeName && <div><dt>Loại vé</dt><dd>{result.ticketTypeName}</dd></div>}
      {result.outcome === 'DUPLICATE' && result.firstCheckinAt && <div><dt>Lần vào đầu tiên</dt><dd>{new Date(result.firstCheckinAt).toLocaleString('vi-VN')}</dd></div>}
      <div><dt>Mã vé</dt><dd>{result.ticketId || 'Không xác định'}</dd></div>
      {result.outcome === 'ACCEPTED' && <div><dt>Lượt vào</dt><dd className="ci-entry">Entry #{result.entryNo}</dd></div>}
      <div><dt>Thời gian quét</dt><dd>{time(result.clientCheckinAt)}</dd></div>
      <div><dt>Xác minh</dt><dd>Máy chủ đã xác nhận</dd></div>
    </dl>}
  </section>;
}

const PROVISIONAL = {
  PROVISIONAL_ADMIT: ['CHO VÀO TẠM THỜI', 'Quyết định tạm thời trên thiết bị, CHƯA phải xác nhận của máy chủ. Máy chủ sẽ xác nhận khi đồng bộ.', 'warning', '!'],
  PROVISIONAL_DENY: ['TỪ CHỐI TẠM THỜI', 'Thiết bị từ chối tạm thời. Máy chủ sẽ xác nhận khi đồng bộ.', 'danger', '×'],
  NO_DECISION: ['CHƯA QUYẾT ĐỊNH ĐƯỢC', 'Thiết bị không đủ cơ sở để quyết định ngoại tuyến. Không cho vào cửa; hãy quét lại khi có mạng.', 'warning', '!'],
};
const PHASE_LABEL = { OFF: 'Chưa chuẩn bị', PREPARING: 'Đang chuẩn bị…', READY: 'Sẵn sàng ngoại tuyến', DEGRADED: 'Suy giảm — không quyết định ngoại tuyến', TERMINATED: 'Quyền ngoại tuyến đã chấm dứt' };

function ProvisionalFeedback({ result }) {
  const [title, description, tone, symbol] = PROVISIONAL[result.decision] || PROVISIONAL.NO_DECISION;
  return <section className={`ci-feedback ${tone}`} aria-live="polite" aria-atomic="true" data-testid="scan-provisional" data-outcome={result.decision} data-authoritative="false">
    <div className="ci-result-symbol">{symbol}</div><h2>{title}</h2><p>{description}</p>
    <dl><div><dt>Căn cứ</dt><dd>{result.reason}</dd></div>{result.stored && <div><dt>Hàng đợi</dt><dd>Đã lưu bền · số thứ tự {result.seq}</dd></div>}
      <div><dt>Xác minh</dt><dd>Chưa có xác nhận của máy chủ</dd></div></dl>
  </section>;
}

function OfflinePanel({ off, online, pinned, setPinned, fingerprint, setFingerprint }) {
  if (OFFLINE_UNSUPPORTED) return <section className="ci-offline" data-testid="offline-panel"><h3>Ngoại tuyến</h3><p>Trình duyệt này không hỗ trợ lưu trữ bền và mật mã cần thiết. Chỉ soát vé trực tuyến.</p></section>;
  const st = off.status;
  return <section className="ci-offline" data-testid="offline-panel" data-phase={st?.phase || 'OFF'}>
    <h3>Ngoại tuyến <small>(quyết định tạm thời)</small></h3>
    <p data-testid="offline-phase"><strong>{PHASE_LABEL[st?.phase] || PHASE_LABEL.OFF}</strong>{st?.reason && st.phase !== 'READY' ? ` · ${st.reason}` : ''}</p>
    {st?.notice && <div className="ci-offline-notice" role="alert" data-testid="offline-notice">Quyền soát vé ngoại tuyến đã bị chấm dứt ({st.notice.reason}). Các lượt quét chưa được máy chủ xác nhận vẫn được giữ lại; hãy đồng bộ hoặc liên hệ ban tổ chức.</div>}
    {st && <p data-testid="offline-queue">Hàng đợi: {st.queue.pending} chờ · {st.queue.sending} đang gửi · {st.queue.acked} đã xác nhận · {st.queue.blocked} bị chặn
      {st.lastSyncError ? ` · lỗi đồng bộ: ${st.lastSyncError}` : ''}</p>}
    {st?.queue.outsideSession > 0 && <p role="status">{st.queue.outsideSession} lượt chưa xử lý thuộc phiên khác hoặc chưa xác định được phiên. Dữ liệu vẫn được giữ trên trình duyệt để đối soát.</p>}
    {st?.leaseNotAfter && st.phase === 'READY' && <p>Gia hạn đến {time(st.leaseNotAfter)}</p>}
    {(!st || st.phase === 'OFF') && <><label>Khóa xác minh gói tin cậy (JWK do ban tổ chức cấp khi kích hoạt)
      <textarea rows={3} value={pinned} onChange={(e) => setPinned(e.target.value)} placeholder='{"kty":"RSA","kid":"…","n":"…","e":"AQAB"}' /></label>
      <label>Vân tay khóa (SHA-256, đọc qua kênh khác với kênh cấp khóa)
      <input value={fingerprint} onChange={(e) => setFingerprint(e.target.value)} autoComplete="off" placeholder="hex 64 ký tự" data-testid="pin-fingerprint" /></label>
      <button type="button" className="ci-secondary" disabled={!online || off.busy || !pinned.trim() || !fingerprint.trim()} onClick={() => off.prepare(pinned, fingerprint)}>{off.busy ? 'Đang chuẩn bị…' : 'Chuẩn bị ngoại tuyến'}</button>
      {!online && <p className="ci-hint">Cần có mạng để chuẩn bị ngoại tuyến.</p>}</>}
    {st && st.phase !== 'OFF' && <div className="ci-actions">
      {st.phase !== 'READY' && st.phase !== 'TERMINATED' && <button type="button" className="ci-secondary" disabled={!online || off.busy} onClick={() => off.prepare(pinned, fingerprint)}>Chuẩn bị lại</button>}
      <button type="button" className="ci-secondary" disabled={!online || off.busy || !st.queue.pending} onClick={off.syncNow}>Đồng bộ ngay</button></div>}
  </section>;
}

export default function Checkin() {
  useEffect(() => {
    purgeLegacyStoredKey(); // the credential is memory-only now; drop the value an earlier version stored
    const manifest = document.createElement('link');
    manifest.rel = 'manifest'; manifest.href = '/checkin.webmanifest'; document.head.appendChild(manifest);
    if (import.meta.env.PROD && 'serviceWorker' in navigator) navigator.serviceWorker.register('/checkin-sw.js').catch(() => {});
    return () => manifest.remove();
  }, []);
  const [key, setKey] = useState(''), [draft, setDraft] = useState(''), [session, setSession] = useState(null);
  const [mode, setMode] = useState('camera'), [input, setInput] = useState(''), [online, setOnline] = useState(navigator.onLine);
  const [rows, setRows] = useState([]), [result, setResult] = useState(null), [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false), [connecting, setConnecting] = useState(false);
  const [unresolved, setUnresolved] = useState(null), [conflict, setConflict] = useState(false);
  const [provisional, setProvisional] = useState(null), [pinned, setPinned] = useState(''), [fingerprint, setFingerprint] = useState('');
  const off = useOfflineScanner(key, online);
  const inputRef = useRef(null), processing = useRef(false), attempt = useRef(null), keyRef = useRef('');

  const reload = useCallback(async () => {
    if (!keyRef.current) return;
    const recent = await fetchRecent(keyRef.current, 20);
    if (recent.kind === 'ok') setRows(recent.rows);
    else if (recent.kind === 'unauthorized') lockOut('Thiết bị đã bị thu hồi hoặc khóa không còn hợp lệ.');
  }, []);
  function lockOut(text) {
    keyRef.current = ''; setKey(''); setSession(null); setRows([]); attempt.current = null; setUnresolved(null); setProvisional(null); setMessage(text);
  }
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false);
    window.addEventListener('online', on); window.addEventListener('offline', off);
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off); };
  }, []);
  useEffect(() => { if (mode === 'wedge' && !busy && key) inputRef.current?.focus(); }, [mode, busy, key]);

  async function connect(e) {
    e.preventDefault();
    const candidate = draft.trim();
    if (!candidate) { setMessage('Vui lòng nhập khóa thiết bị.'); return; }
    setConnecting(true); setMessage('');
    const verdict = await fetchSession(candidate);
    setConnecting(false);
    if (verdict.kind === 'ok') {
      keyRef.current = candidate; setKey(candidate); setSession(verdict.session); setDraft(''); setResult(null); setUnresolved(null); setConflict(false);
      setMessage('Đã kết nối thiết bị.');
      const recent = await fetchRecent(candidate, 20); if (recent.kind === 'ok') setRows(recent.rows);
    } else if (verdict.kind === 'unauthorized') setMessage('Khóa thiết bị không hợp lệ hoặc đã bị thu hồi.');
    else setMessage('Chưa kết nối được máy chủ. Hãy kiểm tra mạng và thử lại.');
  }
  function disconnect() {
    lockOut('Đã ngắt kết nối thiết bị. Khóa thiết bị đã được xóa khỏi bộ nhớ trình duyệt.');
    setResult(null); setConflict(false); setInput(''); setDraft('');
  }

  async function run(current) {
    processing.current = true; setBusy(true); setMessage(''); setConflict(false);
    try {
      const verdict = await submitAttempt(keyRef.current, current);
      if (verdict.kind === 'result') {
        attempt.current = null; setUnresolved(null); setResult(verdict.result); setInput('');
        if (['DEVICE_REVOKED', 'DEVICE_NOT_FOUND'].includes(verdict.result.outcome)) lockOut('Thiết bị đã bị thu hồi quyền soát vé. Không cho phép vào cửa.');
        else await reload();
      } else if (verdict.kind === 'conflict') {
        attempt.current = null; setUnresolved(null); setResult(null); setConflict(true);
      } else {
        attempt.current = current; setUnresolved({ reason: verdict.reason }); setResult(null);
      }
    } finally { processing.current = false; setBusy(false); }
  }
  async function recordOffline(payload, original) {
    processing.current = true;
    setBusy(true);
    setMessage('');
    try {
      const decision = await off.scan(payload, original);
      if (decision?.stored) {
        attempt.current = null;
        setUnresolved(null);
        setResult(null);
        setConflict(false);
        setProvisional(decision);
        setInput('');
      } else if (original) {
        setMessage('Chưa lưu được lượt quét ngoại tuyến. Hãy thử lại cùng lượt quét.');
      } else {
        setResult(null);
        setProvisional(decision);
      }
    } catch {
      setMessage('Chưa lưu được lượt quét ngoại tuyến. Hãy thử lại.');
    } finally {
      processing.current = false;
      setBusy(false);
    }
  }

  // Single pipeline for camera, image, scanner (HID) and manual input.
  async function scan(value) {
    const payload = String(value || '').trim();
    if (!payload || processing.current) return;
    if (!keyRef.current) { setMessage('Kết nối thiết bị trước khi soát vé.'); return; }
    if (payload.length > MAX_QR_LENGTH) { setMessage('Nội dung mã QR quá dài.'); return; }
    // The same QR while the online result is unresolved is a retry, including after the browser reports a disconnect.
    const original = attempt.current?.qrPayload === payload ? attempt.current : undefined;
    if (!online && off.ready) {
      await recordOffline(payload, original);
      return;
    }
    setProvisional(null);
    await run(original ?? newScanAttempt(payload));
  }

  const useOffline = () => {
    const original = attempt.current;
    if (original && off.ready && !processing.current) void recordOffline(original.qrPayload, original);
  };
  const retry = () => { if (attempt.current && !processing.current) void run(attempt.current); };
  const abandon = () => { attempt.current = null; setUnresolved(null); };

  const connected = Boolean(key && session);
  return <><Header /><div className="ci-page">
    <div className="ci-container"><section className="ci-intro"><div><p className="ci-eyebrow">SOÁT VÉ TẠI CỔNG • TRỰC TUYẾN</p><h1>Soát vé tại cổng</h1><p>Mọi kết quả đều do máy chủ xác nhận</p></div>
      <div className="ci-device">
        {connected ? <div className="ci-session" data-testid="device-session">
          <strong>{session.label}</strong>
          <p>{session.eventName ? `Sự kiện: ${session.eventName}${session.eventStatus ? ` (${session.eventStatus})` : ''}` : 'Phạm vi: tất cả sự kiện'}</p>
          <button type="button" className="ci-secondary" onClick={disconnect} disabled={busy}>Ngắt kết nối thiết bị</button>
        </div> : <form onSubmit={connect}><label>Khóa thiết bị<div className="ci-key-row"><input type="password" autoComplete="off" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Dán khóa thiết bị do ban tổ chức cấp" disabled={connecting} /><button disabled={connecting} type="submit">{connecting ? 'Đang kiểm tra…' : 'Kết nối'}</button></div></label>
          <p className="ci-hint">Khóa chỉ được giữ trong bộ nhớ của tab này và mất khi tải lại trang.</p></form>}
        <span className={`ci-connection ${online ? 'on' : 'off'}`}><i />{online ? 'Có mạng' : 'Mất mạng'}<small>{online ? 'Kết quả do máy chủ xác nhận' : off.ready ? 'Chế độ ngoại tuyến · quyết định tạm thời' : 'Chưa thể soát vé · không cho vào cửa'}</small></span>
      </div></section></div>
    {message && <div className="ci-message" role="status">{message}<button aria-label="Đóng thông báo" onClick={() => setMessage('')}>×</button></div>}
    <div className="ci-workspace"><section className="ci-main">
      <div className="ci-tabs" role="tablist" aria-label="Chế độ nhận mã">{[['camera', '▣', 'Camera / Ảnh'], ['wedge', '⌗', 'Máy quét'], ['manual', '▤', 'Nhập tay']].map(([id, icon, label]) => <button key={id} role="tab" aria-selected={mode === id} onClick={() => setMode(id)}><span>{icon}</span>{label}</button>)}</div>
      <div className="ci-scan-grid"><div>
        {mode === 'camera' ? <CameraScanner onScan={scan} disabled={!connected || busy || Boolean(unresolved)} />
          : <form className="ci-input-panel" onSubmit={(e) => { e.preventDefault(); void scan(input); }}><span className="ci-input-icon">{mode === 'wedge' ? '⌗' : '▤'}</span>
            <h2>{mode === 'wedge' ? 'Kết nối máy quét của bạn' : 'Nhập mã vé'}</h2>
            <p>{mode === 'wedge' ? 'USB hoặc Bluetooth · Quét mã và nhấn Enter. Giữ con trỏ trong ô nhận mã.' : 'Dán toàn bộ chuỗi nội dung QR để máy chủ kiểm tra.'}</p>
            <label htmlFor="ci-payload">Nội dung mã QR</label>
            {mode === 'wedge'
              ? <input id="ci-payload" ref={inputRef} autoComplete="off" value={input} onChange={(e) => setInput(e.target.value)} disabled={busy || !connected || Boolean(unresolved)} placeholder="Sẵn sàng nhận mã từ máy quét…" />
              : <textarea id="ci-payload" value={input} onChange={(e) => setInput(e.target.value)} rows={5} placeholder="kid.payload.signature" disabled={busy || !connected || Boolean(unresolved)} />}
            <button className="ci-primary" disabled={busy || !connected || Boolean(unresolved) || !input.trim()} type="submit">{busy ? 'Đang kiểm tra…' : 'Kiểm tra vé'}</button></form>}
      </div>
      <div>
        {unresolved ? <section className="ci-feedback warning" role="alert" data-testid="scan-unresolved" data-outcome="UNRESOLVED"><div className="ci-result-symbol">!</div><h2>CHƯA XÁC NHẬN</h2><p>{UNRESOLVED_MESSAGE}</p>
          <div className="ci-actions"><button className="ci-primary" onClick={retry} disabled={busy || !online}>{busy ? 'Đang thử lại…' : 'Thử lại cùng lượt quét'}</button><button className="ci-secondary" onClick={abandon} disabled={busy}>Bỏ qua lượt quét này</button>
          {off.ready && <button className="ci-secondary" data-testid="use-offline" onClick={useOffline} disabled={busy}>Dùng quyết định tạm thời ngoại tuyến</button>}</div></section>
          : conflict ? <section className="ci-feedback danger" role="alert" data-testid="scan-conflict" data-outcome="CONFLICT"><div className="ci-result-symbol">×</div><h2>YÊU CẦU XUNG ĐỘT</h2><p>Mã yêu cầu này đã được dùng cho một lượt quét khác. Không cho vào cửa; hãy quét lại mã vé.</p></section>
            : provisional ? <ProvisionalFeedback result={provisional} /> : <Feedback result={result} />}
      </div></div>
      {connected && <OfflinePanel off={off} online={online} pinned={pinned} setPinned={setPinned} fingerprint={fingerprint} setFingerprint={setFingerprint} />}
    </section>
    <aside className="ci-history"><div className="ci-history-title"><h2>Lượt quét gần đây của thiết bị</h2></div>
      <div className="ci-history-list" data-testid="device-history">{!rows.length ? <div className="ci-history-empty"><span>◷</span><h3>Chưa có lượt quét</h3><p>Lịch sử do máy chủ ghi nhận sẽ xuất hiện tại đây.</p></div>
        : rows.map((row) => <div className="ci-history-item" key={row.id}><span className={`ci-history-icon ${outcomes[row.outcome]?.[2] || 'danger'}`}>{row.outcome === 'ACCEPTED' ? '✓' : '!'}</span>
          <span className="ci-history-copy"><strong>{outcomes[row.outcome]?.[0] || row.outcome} · {row.outcome}</strong><small>Vé {shortId(row.ticketId)}{row.entryNo ? ` · lượt #${row.entryNo}` : ''}</small><small>{time(row.serverReceivedAt)} · {row.serverReceivedAt ? new Date(row.serverReceivedAt).toLocaleDateString('vi-VN') : ''}</small></span></div>)}</div>
    </aside></div>
  </div><Footer /></>;
}
