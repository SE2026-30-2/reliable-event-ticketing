import { useState } from 'react';
import { adminDeviceService, deviceError } from '../../services/adminDeviceService';

const isUuid = (value) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test((value || '').trim());

export default function OfflineAuthorityPanel({ devices = [], fixedEventId = '', preview = false }) {
  const eligibleDevices = devices.filter(
    (d) => d.status === 'ACTIVE' && (fixedEventId ? d.eventId === fixedEventId : Boolean(d.eventId)),
  );
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [designationId, setDesignationId] = useState('');
  const [designation, setDesignation] = useState(null);
  const [snapshot, setSnapshot] = useState(null);
  const [bundleKeys, setBundleKeys] = useState(null);
  const [reviewRows, setReviewRows] = useState(null);
  const [evidenceKind, setEvidenceKind] = useState('E1');
  const [evidenceRef, setEvidenceRef] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  if (preview) return null;

  async function run(action, successMessage) {
    if (busy) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await action();
      if (successMessage) setNotice(successMessage);
    } catch (failure) {
      setError(deviceError(failure));
    } finally {
      setBusy(false);
    }
  }

  async function handleDesignate(event) {
    event.preventDefault();
    const device = eligibleDevices.find((d) => d.deviceId === selectedDeviceId);
    if (!device) {
      setError('Vui lòng chọn thiết bị đang hoạt động thuộc một sự kiện cụ thể.');
      return;
    }
    const targetEventId = fixedEventId || device.eventId;
    await run(async () => {
      const created = await adminDeviceService.designateOffline(targetEventId, device.deviceId);
      setDesignation(created);
      if (created?.designationId) setDesignationId(created.designationId);
      setSnapshot(null);
      setReviewRows(null);
    }, 'Đã cấp chỉ định soát vé ngoại tuyến (GRANTED). Hãy kích hoạt để cắt snapshot và lấy khóa pin.');
  }

  const trimmedId = designationId.trim();
  const validId = isUuid(trimmedId);

  return (
    <section className="ad-panel" aria-labelledby="offline-authority-title" data-testid="offline-authority-panel">
      <details>
        <summary id="offline-authority-title" style={{ cursor: 'pointer', fontWeight: 700, padding: '8px 0' }}>
          Quyền soát vé ngoại tuyến (ADMIN · Batch-08)
        </summary>
        <p className="ad-muted">
          Mỗi sự kiện chỉ có tối đa một thiết bị ACTIVE được chỉ định soát vé ngoại tuyến tại một thời điểm. Thiết bị mới chỉ được chỉ định sau khi quyền cũ đã đóng (CLOSED).
        </p>
        {error && <p className="au-message error" role="alert">{error}</p>}
        {notice && <p className="au-message" role="status">{notice}</p>}

        <form onSubmit={handleDesignate} style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'flex-end', marginBottom: 14 }}>
          <label className="em-field" style={{ flex: '1 1 260px' }}>
            <span>Chọn thiết bị sự kiện (ACTIVE) để chỉ định</span>
            <select
              value={selectedDeviceId}
              onChange={(e) => setSelectedDeviceId(e.target.value)}
              disabled={busy || !eligibleDevices.length}
            >
              <option value="">{eligibleDevices.length ? 'Chọn thiết bị…' : 'Không có thiết bị theo sự kiện đang hoạt động'}</option>
              {eligibleDevices.map((d) => (
                <option key={d.deviceId} value={d.deviceId}>
                  {d.label} ({d.deviceId.slice(0, 8)}…)
                </option>
              ))}
            </select>
          </label>
          <button className="primary" type="submit" disabled={busy || !selectedDeviceId}>
            Chỉ định ngoại tuyến
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => run(async () => { setBundleKeys(await adminDeviceService.offlineBundleKeys()); }, 'Đã tải khóa xác minh gói tin cậy hiện hành.')}
          >
            Xem khóa pin gói tin cậy
          </button>
        </form>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'flex-end', marginBottom: 12 }}>
          <label className="em-field" style={{ flex: '1 1 280px' }}>
            <span>Mã chỉ định ngoại tuyến (Designation UUID)</span>
            <input
              value={designationId}
              onChange={(e) => setDesignationId(e.target.value)}
              placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
              disabled={busy}
              autoComplete="off"
              spellCheck={false}
            />
          </label>
          <button
            type="button"
            className="primary"
            disabled={busy || !validId}
            onClick={() =>
              run(async () => {
                const res = await adminDeviceService.activateOffline(trimmedId);
                setSnapshot(res?.snapshot || null);
                if (res?.pinnedBundleKeys) setBundleKeys(res.pinnedBundleKeys);
                setDesignation((prev) => (prev ? { ...prev, state: 'ACTIVE' } : { designationId: trimmedId, state: 'ACTIVE' }));
              }, 'Đã kích hoạt quyền ngoại tuyến (ACTIVE) và cắt snapshot đầu tiên.')
            }
          >
            Kích hoạt &amp; cắt snapshot
          </button>
          <button
            type="button"
            disabled={busy || !validId}
            onClick={() =>
              run(async () => {
                setSnapshot(await adminDeviceService.refreshOfflineSnapshot(trimmedId));
              }, 'Đã làm mới snapshot danh sách từ chối.')
            }
          >
            Làm mới snapshot
          </button>
          <button
            type="button"
            className="danger-text"
            disabled={busy || !validId}
            onClick={() =>
              run(async () => {
                setDesignation(await adminDeviceService.revokeOffline(trimmedId));
              }, 'Đã thu hồi quyền ngoại tuyến (REVOKED).')
            }
          >
            Thu hồi quyền
          </button>
          <button
            type="button"
            disabled={busy || !validId}
            onClick={() =>
              run(async () => {
                setDesignation(await adminDeviceService.expireOffline(trimmedId));
              }, 'Đã chuyển quyền ngoại tuyến sang hết hạn (EXPIRED).')
            }
          >
            Đánh dấu hết hạn
          </button>
          <button
            type="button"
            disabled={busy || !validId}
            onClick={() =>
              run(async () => {
                setReviewRows(await adminDeviceService.reviewOffline(trimmedId));
              }, 'Đã tải danh sách bản ghi đối soát ngoại tuyến.')
            }
          >
            Xem bản ghi đối soát
          </button>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'flex-end', marginBottom: 12 }}>
          <label className="em-field">
            <span>Loại bằng chứng đóng quyền</span>
            <select value={evidenceKind} onChange={(e) => setEvidenceKind(e.target.value)} disabled={busy}>
              <option value="E1">E1 — Đồng bộ đóng hoàn tất (RECONCILED)</option>
              <option value="E2">E2 — Chấm dứt vận hành (CESSATION)</option>
            </select>
          </label>
          <label className="em-field" style={{ flex: '1 1 240px' }}>
            <span>Mã tham chiếu bằng chứng (tối đa 200 ký tự)</span>
            <input
              value={evidenceRef}
              onChange={(e) => setEvidenceRef(e.target.value)}
              maxLength={200}
              placeholder="VD: INC-2026-01 hoặc biên bản đóng cổng"
              disabled={busy}
            />
          </label>
          <button
            type="button"
            disabled={busy || !validId || !evidenceRef.trim()}
            onClick={() =>
              run(async () => {
                setDesignation(await adminDeviceService.closeOffline(trimmedId, evidenceKind, evidenceRef.trim()));
                setEvidenceRef('');
              }, 'Đã đóng quyền soát vé ngoại tuyến (CLOSED).')
            }
          >
            Đóng quyền (CLOSED)
          </button>
        </div>

        {designation && (
          <p className="ad-muted" data-testid="offline-designation-state">
            Chỉ định <code>{designation.designationId}</code> · Trạng thái: <strong>{designation.state}</strong>
            {designation.epoch ? ` · Epoch #${designation.epoch}` : ''}
            {designation.resolution ? ` · Kết quả đóng: ${designation.resolution}` : ''}
          </p>
        )}
        {snapshot && (
          <p className="ad-muted">
            Snapshot v{snapshot.version} · {snapshot.deniedCount} vé trong danh sách chặn · digest <code>{snapshot.denyDigest?.slice(0, 16)}…</code>
          </p>
        )}
        {Array.isArray(bundleKeys) && (
          <div style={{ marginTop: 8 }}>
            <strong>Khóa xác minh gói tin cậy (copy sang màn /checkin):</strong>
            {!bundleKeys.length ? (
              <p className="ad-muted">Máy chủ chưa cấu hình khóa gói tin cậy ngoại tuyến.</p>
            ) : (
              <ul>
                {bundleKeys.map((k) => (
                  <li key={k.kid || k.fingerprint} style={{ marginTop: 6 }}>
                    <div><code>kid: {k.kid}</code> · Vân tay SHA-256: <code>{k.fingerprint}</code></div>
                    <code style={{ display: 'block', wordBreak: 'break-all', fontSize: 11 }}>{JSON.stringify(k.jwk)}</code>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {Array.isArray(reviewRows) && (
          <p className="ad-muted" style={{ marginTop: 8 }}>
            Bản ghi đối soát ngoại tuyến: <strong>{reviewRows.length}</strong> mục.
          </p>
        )}
      </details>
    </section>
  );
}
