import axiosClient from './axiosClient';

const TIMEOUT = 20000;

export function paymentError(error) {
  const status = error.response?.status;
  if (status === 401) return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.';
  if (status === 403) return 'Bạn không có quyền thực hiện thao tác này.';
  if (status === 404) return 'Không tìm thấy giao dịch với mã đã nhập.';
  if (status === 409) return 'Giao dịch không còn đủ điều kiện hoàn tiền hoặc VNPay đã từ chối yêu cầu. Hãy tra cứu lại trạng thái.';
  if (status === 429) return 'Bạn thao tác quá nhanh. Vui lòng thử lại sau.';
  if (!error.response) return 'Không nhận được phản hồi từ máy chủ. Hãy tra cứu lại trạng thái trước khi thử hoàn tiền lần nữa.';
  return error.response.data?.message || error.response.data?.detail || 'Không thể xử lý giao dịch. Vui lòng thử lại sau.';
}

export const adminPaymentService = {
  lookup: (id, signal, kind = 'reservation') => axiosClient.get(kind === 'payment' ? `/api/admin/payments/${encodeURIComponent(id)}` : `/api/admin/payments/by-reservation/${encodeURIComponent(id)}`, { signal, timeout: TIMEOUT }),
  // The backend accepts a full refund only; amount/reason are not request fields.
  refund: (paymentId) => axiosClient.post(`/api/payment/requests/${encodeURIComponent(paymentId)}/refund`, {}, { timeout: TIMEOUT }),
};
