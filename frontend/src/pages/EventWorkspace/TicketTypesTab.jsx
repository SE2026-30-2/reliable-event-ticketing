import { useState } from 'react';
import { Alert, Button, DateTime, EmptyState, ErrorState, Input, Modal, Money, Skeleton, Table } from '../../components/ui';
import { DateTimeField, SectionHeader, fromLocalInputValue, toLocalInputValue } from '../../components/ui/extra';
import { api, apiError } from './workspaceApi';
import { useAsync } from './useAsync';
import { useEventWorkspace } from './workspaceContext';
import { vndToCents } from './workspaceUtils';

const FORM_ID = 'ticket-type-form';
const num = new Intl.NumberFormat('vi-VN');

function CreateTypeModal({ event, open, onClose, onCreated }) {
  const [f, setF] = useState(() => ({ name: '', price: '', quota: '', maxEntries: '1', bundleSize: '1', validFrom: toLocalInputValue(event.startsAt), validUntil: toLocalInputValue(event.endsAt) }));
  const [errors, setErrors] = useState({}); const [server, setServer] = useState(''); const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e?.target ? e.target.value : e }));
  async function submit(ev) {
    ev.preventDefault(); setServer('');
    const err = {}; let priceCents = 0;
    if (!f.name.trim()) err.name = 'Nhập tên loại vé.';
    try { priceCents = vndToCents(f.price); } catch (e) { err.price = e.message; }
    const quota = Number(f.quota), maxEntries = Number(f.maxEntries), bundleSize = Number(f.bundleSize);
    if (!Number.isInteger(quota) || quota < 1) err.quota = 'Tổng số vé là số nguyên từ 1.';
    if (!Number.isInteger(maxEntries) || maxEntries < 1) err.maxEntries = 'Tối thiểu 1 lượt vào.';
    if (!Number.isInteger(bundleSize) || bundleSize < 1) err.bundleSize = 'Tối thiểu 1 vé mỗi gói.';
    else if (quota && bundleSize > quota) err.bundleSize = 'Số vé mỗi gói không được lớn hơn tổng số vé.';
    const validFrom = fromLocalInputValue(f.validFrom), validUntil = fromLocalInputValue(f.validUntil);
    if (!validFrom || !validUntil || Date.parse(validUntil) <= Date.parse(validFrom)) err.validUntil = 'Khung giờ vào cổng: giờ kết thúc phải sau giờ bắt đầu.';
    setErrors(err); if (Object.keys(err).length) return;
    setBusy(true);
    try { await api.createTicketType(event.eventId, { name: f.name.trim(), priceCents, quota, maxEntries, bundleSize, validFrom, validUntil }); await onCreated(); }
    catch (e) { setServer(apiError(e).message); } finally { setBusy(false); }
  }
  return <Modal open={open} onClose={busy ? undefined : onClose} size="lg" title="Tạo loại vé" description="Loại vé chưa thể sửa hoặc xóa sau khi tạo (chưa hỗ trợ, W-GAP-04). Hãy kiểm tra kỹ trước khi lưu."
    footer={<><Button variant="secondary" onClick={onClose} disabled={busy}>Hủy</Button><Button type="submit" form={FORM_ID} loading={busy} loadingLabel="Đang tạo…">Tạo loại vé</Button></>}>
    <form id={FORM_ID} onSubmit={submit} noValidate className="space-y-4">
      <Input label="Tên loại vé" required maxLength={120} value={f.name} onChange={set('name')} error={errors.name} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Input label="Giá (VNĐ mỗi đơn vị)" required inputMode="numeric" value={f.price} onChange={set('price')} error={errors.price} help="Nhập 0 cho vé miễn phí. Chỉ số nguyên." />
        <Input label="Tổng số vé (quota)" required inputMode="numeric" value={f.quota} onChange={set('quota')} error={errors.quota} />
        <Input label="Số lượt vào cổng mỗi vé" required inputMode="numeric" value={f.maxEntries} onChange={set('maxEntries')} error={errors.maxEntries} help="1 = chỉ vào một lần." />
        <Input label="Số vé mỗi gói" required inputMode="numeric" value={f.bundleSize} onChange={set('bundleSize')} error={errors.bundleSize} help="Gói 4 = mua 1 đơn vị nhận 4 vé." />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <DateTimeField label="Vào cổng từ" required value={f.validFrom} onChange={set('validFrom')} showTimezone={false} />
        <DateTimeField label="Vào cổng đến" required value={f.validUntil} onChange={set('validUntil')} error={errors.validUntil} />
      </div>
      {server && <Alert tone="danger">{server}</Alert>}
    </form>
  </Modal>;
}

export default function TicketTypesTab() {
  const { event, can, reload } = useEventWorkspace();
  const types = useAsync((s) => api.ticketTypes(event.eventId, s), [event.eventId]);
  const [open, setOpen] = useState(false);
  const rows = types.data || [];
  const columns = [
    { key: 'name', header: 'Loại vé', primary: true, render: (t) => t.name },
    { key: 'price', header: 'Giá', align: 'right', render: (t) => <Money cents={t.priceCents} free /> },
    { key: 'quota', header: 'Đã phát hành / tổng', align: 'right', render: (t) => `${num.format(t.issuedCount)} / ${num.format(t.quota)}` },
    { key: 'remaining', header: 'Còn lại', align: 'right', render: (t) => num.format(t.remaining) },
    { key: 'entries', header: 'Lượt vào', align: 'right', render: (t) => t.maxEntries },
    { key: 'bundle', header: 'Vé mỗi gói', align: 'right', render: (t) => t.bundleSize },
    { key: 'valid', header: 'Hiệu lực vào cổng', render: (t) => <><DateTime value={t.validFrom} /> – <DateTime value={t.validUntil} /></> },
  ];
  return (
    <div className="space-y-4">
      <SectionHeader title="Loại vé" description="Giá hiển thị theo đơn vị bán. Vé gói phát hành nhiều vé cho mỗi đơn vị." actions={can.sell && <Button icon="plus" onClick={() => setOpen(true)}>Tạo loại vé</Button>} />
      {event.status === 'DRAFT' && rows.length === 0 && !types.loading && <Alert tone="info" title="Bước tiếp theo">Thêm ít nhất một loại vé trước khi xuất bản sự kiện.</Alert>}
      {types.loading && !types.data && <Skeleton lines={4} label="Đang tải loại vé" />}
      {types.error && <ErrorState description={types.error.message} onRetry={types.reload} />}
      {types.data && (rows.length === 0
        ? <EmptyState icon="ticket" title="Chưa có loại vé" description={can.sell ? 'Tạo loại vé đầu tiên để bắt đầu mở bán.' : 'Sự kiện này không còn nhận thêm loại vé.'} action={can.sell && <Button onClick={() => setOpen(true)}>Tạo loại vé</Button>} />
        : <Table caption="Loại vé của sự kiện" columns={columns} rows={rows} getRowKey={(t) => t.ticketTypeId} />)}
      <p className="text-sm text-ink-600">Sửa hoặc xóa loại vé chưa được hỗ trợ (W-GAP-04).</p>
      {open && <CreateTypeModal event={event} open onClose={() => setOpen(false)} onCreated={async () => { setOpen(false); types.reload(); reload(); }} />}
    </div>
  );
}
