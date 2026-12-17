import { useCallback, useEffect, useRef, useState } from "react";
import { useFocusEffect } from "expo-router";
import { CameraView, useCameraPermissions } from "expo-camera";
import { useNetworkState } from "expo-network";
import { AppState, View, Text } from "react-native";
import {
  Badge,
  Body,
  Button,
  Card,
  Feedback,
  Field,
  Heading,
  Screen,
  Title,
  Notice,
  Icon,
} from "@/components/ui-kit";
import {
  clearOfflineSession,
  getOfflineStatus,
  heartbeatOffline,
  historyFor,
  migratePending,
  prepareOffline,
  submitScan,
  syncScans,
  type OfflineStatus,
  type Scan,
} from "@/lib/checkin";
import { dateTime, messageOf } from "@/lib/types";
import { FilterPanel } from "@/components/filter-panel";

function phaseLabel(phase: OfflineStatus["phase"]) {
  if (phase === "READY") return "SẴN SÀNG NGOẠI TUYẾN";
  if (phase === "PREPARING") return "ĐANG CHUẨN BỊ";
  if (phase === "DEGRADED") return "GIẢM CẤP · CẦN TRỰC TUYẾN";
  if (phase === "TERMINATED") return "ĐÃ CHẤM DỨT QUYỀN NGOẠI TUYẾN";
  return "CHƯA CHUẨN BỊ NGOẠI TUYẾN";
}

function resultHeadline(scan: Scan) {
  if (scan.provisional) {
    if (scan.outcome === "PROVISIONAL_ADMIT")
      return "CHO VÀO TẠM THỜI (CHƯA XÁC NHẬN MÁY CHỦ)";
    if (scan.outcome === "PROVISIONAL_DENY") return "TỪ CHỐI TẠM THỜI";
    return "CHƯA QUYẾT ĐỊNH ĐƯỢC · CẦN KIỂM TRA TRỰC TUYẾN";
  }
  if (scan.outcome === "ACCEPTED") return "VÉ HỢP LỆ";
  if (scan.outcome === "PENDING") return "CHƯA XÁC NHẬN ĐƯỢC · CHƯA CHO VÀO";
  return "KHÔNG CHẤP NHẬN";
}

export default function Checkin() {
  const [permission, requestPermission] = useCameraPermissions();
  const network = useNetworkState();
  const [deviceKey, setDeviceKey] = useState("");
  const [pinnedKeysText, setPinnedKeysText] = useState("");
  const [fingerprintsText, setFingerprintsText] = useState("");
  const [offlineMode, setOfflineMode] = useState(false);
  const [offlineStatus, setOfflineStatus] = useState<OfflineStatus | null>(
    null,
  );
  const [payload, setPayload] = useState("");
  const [camera, setCamera] = useState(false);
  const [focused, setFocused] = useState(true);
  const [foreground, setForeground] = useState(
    AppState.currentState === "active",
  );
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [history, setHistory] = useState<Scan[]>([]);
  const [result, setResult] = useState<Scan>();
  const [filter, setFilter] = useState("all");
  const [limit, setLimit] = useState(30);
  const [autoSync, setAutoSync] = useState(true);
  const [scannerInput, setScannerInput] = useState(false);

  useFocusEffect(
    useCallback(() => {
      setFocused(true);
      return () => {
        setFocused(false);
        setCamera(false);
      };
    }, []),
  );

  useEffect(() => {
    const subscription = AppState.addEventListener("change", (state) =>
      setForeground(state === "active"),
    );
    return () => subscription.remove();
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      await migratePending();
      if (active) setReady(true);
    })().catch((err) => {
      if (active) setError(messageOf(err));
    });
    return () => {
      active = false;
    };
  }, []);

  const refreshLocalState = useCallback(async (key: string) => {
    const trimmed = key.trim();
    if (!trimmed) {
      setHistory([]);
      setOfflineStatus(null);
      return;
    }
    const [scans, status] = await Promise.all([
      historyFor(trimmed),
      getOfflineStatus(trimmed),
    ]);
    setHistory(scans);
    setOfflineStatus(status);
  }, []);

  useEffect(() => {
    let active = true;
    if (deviceKey.trim() && ready) {
      Promise.all([
        historyFor(deviceKey.trim()),
        getOfflineStatus(deviceKey.trim()),
      ])
        .then(([scans, status]) => {
          if (active) {
            setHistory(scans);
            setOfflineStatus(status);
          }
        })
        .catch((err) => {
          if (active) setError(messageOf(err));
        });
    }
    return () => {
      active = false;
    };
  }, [deviceKey, ready]);

  async function act(task: () => Promise<void>) {
    if (lock.current || !ready) return;
    lock.current = true;
    setBusy(true);
    setCamera(false);
    setError("");
    setNotice("");
    try {
      await task();
    } catch (err) {
      setError(messageOf(err));
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  async function scan(value: string) {
    if (!deviceKey.trim() || !value.trim() || lock.current) return;
    setResult(undefined);
    await act(async () => {
      const response = await submitScan(deviceKey.trim(), value.trim(), {
        offlineMode,
      });
      setResult(response.scan);
      setPayload("");
      await refreshLocalState(deviceKey.trim());
      if (response.networkError) setError(response.networkError);
    });
  }

  const pending = history.filter((s) => s.pending).length;
  const blocked = history.filter((s) => s.syncState === "BLOCKED").length;

  async function sync() {
    await act(async () => {
      const count = await syncScans(deviceKey.trim());
      const scans = await historyFor(deviceKey.trim());
      const status = await getOfflineStatus(deviceKey.trim());
      setHistory(scans);
      setOfflineStatus(status);
      setResult(scans[0]);
      setNotice(`Đã đồng bộ ${count} lượt quét.`);
    });
  }

  const syncRef = useRef(sync);
  useEffect(() => {
    syncRef.current = sync;
  });

  useEffect(() => {
    if (
      !autoSync ||
      !focused ||
      !foreground ||
      !ready ||
      network.isConnected === false ||
      !deviceKey.trim() ||
      pending === 0
    )
      return;
    const timer = setInterval(() => {
      void syncRef.current();
    }, 15000);
    return () => clearInterval(timer);
  }, [
    autoSync,
    focused,
    foreground,
    ready,
    deviceKey,
    pending,
    network.isConnected,
  ]);

  useEffect(() => {
    if (
      !focused ||
      !foreground ||
      !ready ||
      network.isConnected === false ||
      !deviceKey.trim() ||
      offlineStatus?.phase !== "READY"
    )
      return;
    const timer = setInterval(() => {
      void heartbeatOffline(deviceKey.trim())
        .then((status) => setOfflineStatus(status))
        .catch(() => {});
    }, 30000);
    return () => clearInterval(timer);
  }, [
    focused,
    foreground,
    ready,
    deviceKey,
    network.isConnected,
    offlineStatus?.phase,
  ]);

  const visible = history.filter(
    (s) =>
      filter === "all" ||
      (filter === "pending"
        ? s.pending || s.syncState === "BLOCKED"
        : filter === "ACCEPTED"
          ? s.outcome === "ACCEPTED" || s.outcome === "PROVISIONAL_ADMIT"
          : s.outcome !== "ACCEPTED" && s.outcome !== "PROVISIONAL_ADMIT"),
  );

  const isPositive = result?.outcome === "ACCEPTED";
  const isProvisionalAdmit =
    result?.provisional && result.outcome === "PROVISIONAL_ADMIT";

  return (
    <Screen>
      <Title>Soát vé tại cổng</Title>
      <Body muted>Kiểm tra và xác thực vé tham dự sự kiện</Body>
      <Badge>
        {network.isConnected === false
          ? offlineStatus?.phase === "READY"
            ? "NGOẠI TUYẾN · CHẾ ĐỘ TẠM THỜI"
            : "NGOẠI TUYẾN"
          : "CÓ KẾT NỐI MẠNG"}
      </Badge>
      {offlineStatus && offlineStatus.phase !== "OFF" && (
        <Badge>{phaseLabel(offlineStatus.phase)}</Badge>
      )}
      {offlineStatus?.phase === "TERMINATED" && (
        <Notice>
          Quyền soát vé ngoại tuyến đã chấm dứt ({offlineStatus.reason}). Không
          nhận thêm lượt quét tạm thời; hàng đợi vẫn được giữ nguyên để đối soát.
        </Notice>
      )}
      <Feedback message={error} />
      {!!notice && <Notice success>{notice}</Notice>}
      <FilterPanel title="Cài đặt thiết bị">
        <Card>
          <Field
            label="Khóa thiết bị"
            value={deviceKey}
            onChangeText={(value) => {
              setDeviceKey(value);
              clearOfflineSession();
              setOfflineMode(false);
              setOfflineStatus(null);
              setHistory([]);
              setResult(undefined);
            }}
            secureTextEntry
            autoCapitalize="none"
            editable={!busy}
          />
          <Heading>Chuẩn bị ngoại tuyến (Batch-08)</Heading>
          <Body muted>
            Dán khóa công khai JWK và dấu vân tay SHA-256 do quản trị viên cung
            cấp khi kích hoạt ủy quyền. Thiết bị không bao giờ tự tin tưởng khóa
            nằm trong bundle.
          </Body>
          <Field
            label="Khóa công khai ghim (JWK JSON)"
            value={pinnedKeysText}
            onChangeText={setPinnedKeysText}
            multiline
            autoCapitalize="none"
            editable={!busy}
          />
          <Field
            label="Dấu vân tay SHA-256 của khóa ghim"
            value={fingerprintsText}
            onChangeText={setFingerprintsText}
            autoCapitalize="none"
            editable={!busy}
          />
          <Button
            secondary
            title="Chuẩn bị ngoại tuyến"
            disabled={
              !ready ||
              !deviceKey.trim() ||
              !pinnedKeysText.trim() ||
              !fingerprintsText.trim()
            }
            busy={busy}
            onPress={() =>
              act(async () => {
                const status = await prepareOffline(
                  deviceKey.trim(),
                  pinnedKeysText.trim(),
                  fingerprintsText.trim(),
                );
                setOfflineStatus(status);
                if (status.phase === "READY") {
                  setNotice(
                    "Đã xác minh trust bundle và hiệu chuẩn đồng hồ máy chủ. Sẵn sàng soát vé ngoại tuyến (quyết định tạm thời).",
                  );
                } else {
                  setError(
                    `Không thể chuẩn bị ngoại tuyến: ${status.reason}.`,
                  );
                }
              })
            }
          />
          {offlineStatus?.phase === "READY" && (
            <>
              <Button
                secondary
                title={
                  offlineMode
                    ? "Chế độ quét ngoại tuyến: Bật"
                    : "Chế độ quét ngoại tuyến: Tắt"
                }
                disabled={busy}
                onPress={() => setOfflineMode(!offlineMode)}
              />
              <Button
                secondary
                title="Gia hạn lease & kiểm tra quyền"
                disabled={busy}
                onPress={() =>
                  act(async () => {
                    const status = await heartbeatOffline(deviceKey.trim());
                    setOfflineStatus(status);
                    if (status.phase === "READY") {
                      setNotice("Đã gia hạn lease ngoại tuyến.");
                    } else {
                      setError(`Quyền ngoại tuyến đã dừng: ${status.reason}.`);
                    }
                  })
                }
              />
              {!!offlineStatus.leaseNotAfter && (
                <Body muted>
                  Hạn lease: {dateTime(offlineStatus.leaseNotAfter)} · Đồng hồ:{" "}
                  {offlineStatus.clockState}
                </Body>
              )}
            </>
          )}
          <Badge>CHỜ ĐỒNG BỘ: {pending}</Badge>
          {blocked > 0 && <Badge>BỊ CHẶN CẦN ĐỐI SOÁT: {blocked}</Badge>}
          <Button
            title="Đồng bộ lượt quét"
            disabled={!ready || !deviceKey.trim() || pending === 0}
            busy={busy}
            onPress={sync}
          />
          <Button
            secondary
            title={autoSync ? "Tự đồng bộ: Bật" : "Tự đồng bộ: Tắt"}
            disabled={busy}
            onPress={() => setAutoSync(!autoSync)}
          />
          <Body muted>
            Hàng đợi được lưu bền vững trên thiết bị, giữ nguyên mã idempotency
            và thứ tự seq khi thử lại. Quyết định ngoại tuyến luôn là tạm thời
            cho tới khi máy chủ xác nhận từng mục.
          </Body>
        </Card>
      </FilterPanel>
      {!camera && (
        <View
          style={{
            height: 205,
            borderRadius: 18,
            backgroundColor: "#241746",
            alignItems: "center",
            justifyContent: "center",
            gap: 14,
          }}
        >
          <Icon name="scan" color="#c4b1ff" size={72} />
          <Text
            style={{
              color: "#ded5f2",
              fontSize: 13,
              paddingHorizontal: 22,
              textAlign: "center",
            }}
          >
            Chọn quét camera hoặc nhập nội dung QR bên dưới.
          </Text>
        </View>
      )}
      <Card>
        <Button
          secondary
          title={
            scannerInput ? "Chế độ máy quét Bluetooth / USB" : "Chế độ nhập tay"
          }
          disabled={busy}
          onPress={() => setScannerInput(!scannerInput)}
        />
        <Field
          label="Nội dung mã QR"
          value={payload}
          onChangeText={setPayload}
          multiline={!scannerInput}
          returnKeyType="done"
          onSubmitEditing={() => {
            void scan(payload);
          }}
          autoCapitalize="none"
          editable={!busy}
          maxLength={16384}
        />
        <Button
          title="Kiểm tra vé"
          busy={busy}
          disabled={!ready || !deviceKey.trim() || !payload.trim()}
          onPress={() => scan(payload)}
        />
        <Button
          secondary
          title={camera ? "Đóng camera" : "Quét mã bằng camera"}
          disabled={!ready || busy || !deviceKey.trim()}
          onPress={async () => {
            if (camera) {
              setCamera(false);
              return;
            }
            try {
              const allowed =
                permission?.granted || (await requestPermission()).granted;
              if (allowed) setCamera(true);
              else
                setError(
                  "Chưa có quyền camera. Cho phép camera trong cài đặt hoặc nhập nội dung QR.",
                );
            } catch (err) {
              setError(messageOf(err));
            }
          }}
        />
      </Card>
      {camera && focused && foreground && permission?.granted && (
        <View
          style={{
            height: 260,
            overflow: "hidden",
            borderRadius: 18,
            backgroundColor: "#201842",
          }}
        >
          <CameraView
            style={{ flex: 1 }}
            facing="back"
            barcodeScannerSettings={{ barcodeTypes: ["qr"] }}
            onBarcodeScanned={({ data }) => {
              void scan(data);
            }}
          />
          <View
            pointerEvents="none"
            style={{
              position: "absolute",
              top: "14%",
              left: "18%",
              width: "64%",
              height: "72%",
              borderWidth: 3,
              borderColor: "#b8a2ff",
              borderRadius: 18,
            }}
          >
            <View
              style={{
                position: "absolute",
                top: "50%",
                height: 2,
                backgroundColor: "#5cf59c",
                width: "100%",
              }}
            />
          </View>
        </View>
      )}
      {result && (
        <Card
          style={{
            backgroundColor: isPositive
              ? "#e4f8ea"
              : isProvisionalAdmit
                ? "#fff7e0"
                : "#fff1f3",
            borderColor: isPositive
              ? "#a9dfb9"
              : isProvisionalAdmit
                ? "#f5d08a"
                : "#ffc4d0",
          }}
        >
          <Icon
            name={isPositive || isProvisionalAdmit ? "check" : "close"}
            color={
              isPositive
                ? "#138b35"
                : isProvisionalAdmit
                  ? "#b26a00"
                  : "#c32943"
            }
            size={32}
          />
          <Badge>
            {result.provisional
              ? "QUYẾT ĐỊNH TẠM THỜI · CHỜ MÁY CHỦ XÁC NHẬN"
              : result.pending
                ? "CHỜ ĐỒNG BỘ MÁY CHỦ"
                : "MÁY CHỦ ĐÃ XÁC NHẬN"}
          </Badge>
          <Heading>{resultHeadline(result)}</Heading>
          <Body>{result.outcome}</Body>
          {!!result.detail && <Body>{result.detail}</Body>}
          {!!result.ticketId && <Body muted>Mã vé: {result.ticketId}</Body>}
          {!!result.entryNo && <Body>Lượt vào: {result.entryNo}</Body>}
          {typeof result.seq === "number" && (
            <Body muted>Thứ tự ngoại tuyến (seq): #{result.seq}</Body>
          )}
          <Body muted>
            {dateTime(result.serverReceivedAt || result.clientCheckinAt)}
          </Body>
        </Card>
      )}
      <Notice>
        Chế độ ngoại tuyến yêu cầu ủy quyền từ quản trị viên cùng khóa công khai
        ghim và dấu vân tay SHA-256. Mọi quyết định ngoại tuyến đều là tạm thời
        cho đến khi máy chủ xác nhận từng mục.
      </Notice>
      <Heading>Lịch sử thiết bị ({history.length})</Heading>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
        {[
          ["all", "Tất cả"],
          ["ACCEPTED", "Cho vào"],
          ["rejected", "Chưa cho vào"],
          ["pending", "Chờ đồng bộ"],
        ].map(([key, label]) => (
          <Button
            key={key}
            title={label}
            secondary={filter !== key}
            onPress={() => {
              setFilter(key);
              setLimit(30);
            }}
          />
        ))}
      </View>
      {visible.slice(0, limit).map((s) => (
        <Card key={s.idempotencyKey}>
          <Badge>
            {s.syncState === "BLOCKED"
              ? "BỊ CHẶN"
              : s.pending
                ? "CHỜ ĐỒNG BỘ"
                : "ĐÃ ĐỒNG BỘ"}
          </Badge>
          <Body>
            {s.outcome} · {s.ticketId || "Không xác định vé"}
          </Body>
          {!!s.localReason && s.pending && (
            <Body muted>Lý do cục bộ: {s.localReason}</Body>
          )}
          {!!s.lastError && (
            <Body muted>Trạng thái đồng bộ: {s.lastError}</Body>
          )}
          <Body muted>{dateTime(s.clientCheckinAt)}</Body>
          {!!s.localOutcome && s.localOutcome !== s.outcome && (
            <Body>Kết quả tạm thời trước đó: {s.localOutcome}</Body>
          )}
          <Button
            secondary
            title="Xem kết quả lượt quét"
            onPress={() => setResult(s)}
          />
        </Card>
      ))}
      {visible.length > limit && (
        <Button
          secondary
          title="Xem thêm lịch sử"
          onPress={() => setLimit(limit + 30)}
        />
      )}
    </Screen>
  );
}
