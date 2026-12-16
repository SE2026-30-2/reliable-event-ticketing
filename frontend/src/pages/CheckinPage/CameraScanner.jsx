import { useEffect, useRef, useState } from 'react';
import jsQR from 'jsqr';
import { MAX_QR_LENGTH } from '../../services/checkinService';
import { shouldSubmitFrame, validateImageFile } from './scannerRules';

export default function CameraScanner({ onScan, disabled }) {
  const video = useRef(null), stream = useRef(null), scan = useRef(onScan), lastFrame = useRef(null);
  const [running, setRunning] = useState(false), [error, setError] = useState(''), [torch, setTorch] = useState(false);
  const [cameras, setCameras] = useState([]), [cameraId, setCameraId] = useState('');
  const secure = typeof window === 'undefined' || window.isSecureContext !== false;
  useEffect(() => { scan.current = onScan; }, [onScan]);
  useEffect(() => {
    if (!running || disabled) return;
    let cancelled = false, timer;
    const element0 = video.current;
    const canvas = document.createElement('canvas'), context = canvas.getContext('2d', { willReadFrequently: true });
    async function start() {
      try {
        const constraint = cameraId ? { deviceId: { exact: cameraId } } : { facingMode: { ideal: 'environment' } };
        const media = await navigator.mediaDevices.getUserMedia({ video: { ...constraint, width: { ideal: 1280 } }, audio: false });
        if (cancelled) { media.getTracks().forEach((t) => t.stop()); return; }
        stream.current = media;
        video.current.srcObject = media;
        await video.current.play();
        try { setCameras((await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'videoinput')); } catch { /* labels are optional */ }
        async function frame() {
          if (cancelled) return;
          try {
            const element = video.current;
            if (element?.readyState >= 2 && element.videoWidth) {
              canvas.width = Math.min(800, element.videoWidth);
              canvas.height = Math.round(canvas.width * element.videoHeight / element.videoWidth);
              context.drawImage(element, 0, 0, canvas.width, canvas.height);
              const value = jsQR(context.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height)?.data;
              if (value && value.length <= MAX_QR_LENGTH && !cancelled && shouldSubmitFrame(lastFrame.current, value, Date.now())) {
                lastFrame.current = { value, at: Date.now() };
                await scan.current(value, 'camera');
              } else if (value) lastFrame.current = { value, at: lastFrame.current?.value === value ? lastFrame.current.at : Date.now() };
            }
          } catch { /* A single unreadable frame must not stop the scanner. */ }
          if (!cancelled) timer = setTimeout(frame, 200);
        }
        void frame();
      } catch (e) {
        if (cancelled) return;
        const messages = {
          NotAllowedError: 'Chưa được cấp quyền camera. Hãy cho phép camera trong cài đặt trình duyệt hoặc chọn Tải ảnh / Nhập tay.',
          NotFoundError: 'Không tìm thấy camera trên thiết bị này.',
          NotReadableError: 'Camera đang được ứng dụng khác sử dụng.',
          OverconstrainedError: 'Camera đã chọn không khả dụng. Hãy chọn camera khác.',
        };
        setError(messages[e.name] || 'Không mở được camera. Kiểm tra thiết bị và sử dụng HTTPS hoặc localhost.');
        setRunning(false);
      }
    }
    void start();
    return () => {
      cancelled = true; clearTimeout(timer);
      stream.current?.getTracks().forEach((t) => t.stop()); stream.current = null; // release the camera on stop/unmount/mode change
      if (element0) element0.srcObject = null;
    };
  }, [running, disabled, cameraId]);
  async function upload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    const problem = validateImageFile(file);
    if (problem) { setError(problem); return; }
    try {
      const bitmap = await createImageBitmap(file), canvas = document.createElement('canvas');
      const scale = Math.min(1, 2000 / Math.max(bitmap.width, bitmap.height));
      canvas.width = Math.round(bitmap.width * scale); canvas.height = Math.round(bitmap.height * scale);
      const ctx = canvas.getContext('2d'); ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height); bitmap.close();
      const result = jsQR(ctx.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height); // decoded locally; the image is never uploaded
      if (!result) throw new Error('Không tìm thấy mã QR trong ảnh.');
      if (result.data.length > MAX_QR_LENGTH) throw new Error('Nội dung mã QR quá dài.');
      setError(''); await onScan(result.data, 'image');
    } catch (e) { setError(e.message || 'Không đọc được ảnh QR.'); }
  }
  async function toggleTorch() {
    try {
      const track = stream.current?.getVideoTracks()[0];
      if (!track?.getCapabilities?.().torch) throw new Error('Camera này không hỗ trợ đèn pin.');
      await track.applyConstraints({ advanced: [{ torch: !torch }] }); setTorch(!torch);
    } catch (e) { setError(e.message); }
  }
  return <><div className="ci-camera">
    <video ref={video} muted playsInline aria-label="Camera quét mã vé" />
    <div className="ci-camera-shade" /><div className="ci-viewfinder"><i /><i /><i /><i />{running && !disabled && <span className="ci-scan-line" />}</div>
    {(!running || disabled) && <div className="ci-camera-prompt"><span>▣</span><h2>Đưa mã QR vào khung</h2><p>Quét vé nhanh chóng, chính xác</p>
      {!secure && <p className="ci-error" role="alert">Camera cần HTTPS hoặc localhost. Trang này đang mở qua kết nối không an toàn; hãy dùng Tải ảnh hoặc Nhập tay.</p>}
      <button className="ci-primary" disabled={disabled || !secure} onClick={() => { setError(''); setRunning(true); }}>Bật camera</button></div>}
    <div className="ci-camera-controls"><button aria-label="Bật hoặc tắt đèn pin" disabled={!running || disabled} onClick={toggleTorch}>ϟ</button><button disabled={disabled || !secure} onClick={() => { setError(''); setRunning(!running); }}>{running ? '● Dừng camera' : '● Camera đang tắt'}</button><label className={disabled ? 'ci-disabled' : ''} title="Quét QR từ ảnh">▧<span className="ci-sr">Chọn ảnh QR</span><input type="file" accept="image/png,image/jpeg" disabled={disabled} onChange={upload} /></label></div>
  </div>{cameras.length > 1 && <label className="ci-camera-select">Camera<select value={cameraId} onChange={(e) => setCameraId(e.target.value)}><option value="">Camera sau (mặc định)</option>{cameras.map((c, i) => <option key={c.deviceId} value={c.deviceId}>{c.label || `Camera ${i + 1}`}</option>)}</select></label>}
  {error && <p className="ci-error" role="alert">{error}</p>}</>;
}
