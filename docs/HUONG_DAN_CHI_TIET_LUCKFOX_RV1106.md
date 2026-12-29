# BẢNG HƯỚNG DẪN CHI TIẾT SỬ DỤNG ROCKCHIP LUCKFOX RV1106 (TỪ PHẦN CỨNG ĐẾN PHẦN MỀM)

Tài liệu hướng dẫn lắp đặt, đấu dây, nạp hệ điều hành, giải phóng chân GPIO, kiểm tra luồng Camera trực tiếp (`📷 Xem Cam`) và vận hành máy quét rập CNC `2000 × 1000 mm` xuất `DWG / DXF 1:1` sử dụng bo **Rockchip Luckfox Pico Pro / Max (`RV1106`)**.

---

## BẢNG 1 — DANH MỤC LINH KIỆN CỤM ĐẦU QUÉT LUCKFOX RV1106

| STT | Hạng mục / File In 3D | Mã linh kiện chuẩn khuyên dùng | Thông số & Vai trò trong máy |
| :-: | :--- | :--- | :--- |
| 1 | **Bo xử lý trung tâm** | **Luckfox Pico Pro** (`128MB`) hoặc **Luckfox Pico Max** (`256MB` — *khuyên dùng*) | Chip **Rockchip RV1106G2 / RV1106G3** (`72 × 21 mm`), tích sẵn cổng `RJ45 LAN`, `USB Type-C`, `MicroSD`, cổng camera `20-pin MIPI CSI-2` và Hardware ISP |
| 2 | **Camera quang học** | **Luckfox SC3336 3MP Camera (A)** *(hoặc MIS5001 5MP 20-pin)* | Bo `24 × 24 mm`, cáp dẹt **`20-pin` bước `0.5 mm`**, độ phân giải `2304 × 1296`, gắn ở cao độ thấu kính `Z = 121.8 mm` cho vùng nhìn `FOV = 118.0 × 66.4 mm` |
| 3 | **Vỏ hộp & Nắp in 3D** | `04E_Luckfox_RV1106_Enclosure_Pad_x1.stl` + `04F_Luckfox_RV1106_Cover_With_3010_Fan_Mount_x1.stl` | Bắt trực tiếp lên ngàm cân chỉnh nghiêng 2 trục `04D_ScanHead_RollPitch_Leveling_Gimbal_x1.stl` trên xe trục X |
| 4 | **Quạt tản nhiệt & Nguồn hạ áp** | Quạt **`3010` `5V DC`** (`30 × 30 × 10 mm`) + Mạch **`Mini-360 / MP1584EN`** (`12V -> 5.1V`) | Nhận nguồn `12V` từ nguồn tổ ong góc máy đi qua xích điện, hạ xuống **`5.10V DC`** tại đầu quét cấp cho Luckfox (`VSYS`), Relay và Quạt `3010` |
| 5 | **Chiếu sáng đồng trục** | **Relay `5V` 1 kênh** + **Đèn Vòng `Ring LED Ø66 mm` (`12V` hoặc `5V`)** | Soi thẳng đứng từ quanh ống kính xuống mặt phôi rập gỗ/nhựa giúp loại bỏ bóng đổ mép rập |
| 6 | **Đệm mức logic & Driver** | **Mạch `ULN2803A`** (+ điện trở kéo lên `5V`) + **`3× A4988` Breakout** | Nâng mức tín hiệu `3.3V` từ GPIO của Luckfox RV1106 lên `5V` khỏe, cách ly nhiễu trước khi vào 3 driver `A4988` lái 3 động cơ `Step 42` (`Y1, Y2, X`) |

---

## BẢNG 2 — SƠ ĐỒ ĐẤU NỐI CHÂN VẬT LÝ & SỐ CHÂN LINUX SYSFS TRÊN LUCKFOX RV1106

> **Công thức quy đổi số chân Linux trên chip Rockchip RV1106:**
> `Số GPIO Linux = (Bank × 32) + (Group × 8) + Index` *(với `A = 0, B = 1, C = 2, D = 3`)*.
> Toàn bộ mã số chân dưới đây đã được khai báo khớp 100% trong `lak_app/lak_config.py`, `embedded_boards/lak_board_agent.py` và `embedded_boards/lak_rv1106_daemon.c`.

| Nhóm chức năng | Tín hiệu trên máy CNC | Tên chân trên sơ đồ Luckfox Pico Pro / Max | Số GPIO Linux (`sysfs`) | Đấu tới linh kiện đích | Ghi chú điện tử quan trọng |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **Nguồn nuôi bo** | `+5.1V DC` | **`VSYS`** *(gần cổng USB-C)* | — | Ngõ ra `OUT+ (5.1V)` mạch Mini 5V | **Chỉnh biến trở Mini 5V đạt đúng `5.05V – 5.15V` trước khi hàn/cắm vào `VSYS`!** |
| **Mass chung** | `GND` | **`GND`** *(nối chung tất cả GND)* | — | `OUT-` Mini 5V & `GND` của `ULN2803A` + `KW11` | Bắt buộc nối chung `GND` giữa Luckfox, ULN2803A và nguồn tổ ong 12V |
| **Cho phép Motor** | `PIN_ENA` | **`GPIO1_C7`** | **`55`** | Ngõ vào `IN1` mạch `ULN2803A` -> chân `EN` của `3× A4988` | `ULN2803A` đảo mức: Luckfox xuất `HIGH (1)` -> `ULN` kéo `EN` xuống `LOW (0)` = **Khóa giữ motor** |
| **Trục Y1 (Trái)** | `PIN_Y1_STEP` (`PUL`) | **`GPIO1_C6`** | **`54`** | `IN2` `ULN2803A` -> `STEP` Driver Y1 | Xung bước `5 µs` (`80.0 steps/mm` ở vi bước `1/16`, puly `GT2-20T`) |
| **Trục Y1 (Trái)** | `PIN_Y1_DIR` (`DIR`) | **`GPIO1_C5`** | **`53`** | `IN3` `ULN2803A` -> `DIR` Driver Y1 | Chiều quay motor Y1 bên trái |
| **Trục Y2 (Phải)** | `PIN_Y2_STEP` (`PUL`) | **`GPIO1_C4`** | **`52`** | `IN4` `ULN2803A` -> `STEP` Driver Y2 | Tách riêng chân `Y1` và `Y2` để **Homing tự căn vuông góc dầm ngang X (`Dual-Y Auto-Squaring`)** |
| **Trục Y2 (Phải)** | `PIN_Y2_DIR` (`DIR`) | **`GPIO1_D1`** | **`57`** | `IN5` `ULN2803A` -> `DIR` Driver Y2 | Nếu Y2 chạy ngược chiều Y1, đảo chiều giắc 4 dây cuộn dây Step42 Y2 |
| **Trục X (Dầm ngang)** | `PIN_X_STEP` (`PUL`) | **`GPIO1_D0`** | **`56`** | `IN6` `ULN2803A` -> `STEP` Driver X | Xung bước xe đầu quét trục X |
| **Trục X (Dầm ngang)** | `PIN_X_DIR` (`DIR`) | **`GPIO1_D2`** | **`58`** | `IN7` `ULN2803A` -> `DIR` Driver X | Chiều chạy xe trục X |
| **Đèn Vòng LED** | `PIN_LED_RELAY` | **`GPIO1_D3`** | **`59`** | Chân `IN` mạch **Relay 5V** -> Bật/Tắt `Ring LED Ø66 mm` | Kích mức `HIGH (3.3V)` bật sáng đèn LED đồng trục khi soi cam / quét rập |
| **Công tắc gốc Y1** | `KW11_Y1_HOME` | **`GPIO2_A0`** | **`64`** | Chân **`NC`** công tắc `[KW11-3Z-2]` Y1-Home | Chân `COM` nối `GND`; kéo trở treo `10 kΩ` lên **`3V3`** (Bình thường = `0`, Chạm cử/đứt dây = `1`) |
| **Công tắc gốc Y2** | `KW11_Y2_HOME` | **`GPIO2_A1`** | **`65`** | Chân **`NC`** công tắc `[KW11-3Z-2]` Y2-Home | Chân `COM` nối `GND` + trở treo `10 kΩ` lên **`3V3`** (tuyệt đối không kéo lên `5V`!) |
| **Công tắc cuối Y** | `KW11_Y_MAX` | **`GPIO2_A2`** | **`66`** | Chân **`NC`** công tắc `[KW11-3Z-2]` Y-Max | Bảo vệ cuối hành trình `Y = 1850 mm` |
| **Công tắc gốc X** | `KW11_X_HOME` | **`GPIO2_A3`** | **`67`** | Chân **`NC`** công tắc `[KW11-3Z-2]` X-Home | Gốc `X = 0 mm` trên dầm ngang |
| **Công tắc cuối X** | `KW11_X_MAX` | **`GPIO2_A4`** | **`68`** | Chân **`NC`** công tắc `[KW11-3Z-2]` X-Max | Bảo vệ cuối hành trình `X = 850 mm` |
| **Camera MIPI CSI** | Cáp dẹt **`20-pin 0.5mm`** | **Cổng ZIF `CSI` trên lưng bo** | `rkisp` | **Camera `SC3336 3MP`** | Mở lẫy đen nhẹ tay, **hướng mặt lá đồng kim loại của cáp úp đúng chiều tiếp điểm của khe ZIF** theo ký hiệu trên bo, khóa chặt lẫy trước khi cấp nguồn |

---

## BẢNG 3 — QUY TRÌNH 6 GIAI ĐOẠN CÀI ĐẶT TỪ PHẦN CỨNG ĐẾN PHẦN MỀM (`LAK STUDIO`)

| Giai đoạn | Thao tác thực hiện chi tiết | Lệnh chạy / Thông số kiểm tra | Kết quả đạt chuẩn (`Check OK`) |
| :--- | :--- | :--- | :--- |
| **Bước 1: Nạp Firmware Linux cho Luckfox** | 1. Mở kho Google Drive chính thức của hãng Luckfox: `https://drive.google.com/drive/folders/1u_NjMInOKLcOb9zYSmoMiDgt_rQ0EnKV` (hoặc trang tải `https://wiki.luckfox.com/Luckfox-Pico-RV1106/Downloads`) -> tải **`DriverAssitant`**, **`SocToolKit`** và bản Image **Buildroot (SPI NAND)** cho `Pico Pro` hoặc `Pico Max`.<br>2. Nhấn giữ nút **`BOOT`** trên bo Luckfox, cắm cáp `USB Type-C` vào máy tính rồi nhả nút `BOOT`.<br>3. Trên `SocToolKit`, chọn `RV1106` -> bấm `Search Path` trỏ tới thư mục Image -> bấm `Download` để nạp. | • Nạp vào chip nhớ `SPI NAND` (khởi động siêu nhanh trong ~4 giây) hoặc thẻ `MicroSD` (`Ubuntu`). | Đèn LED báo trạng thái trên bo Luckfox nhấp nháy nhịp nhàng sau khi rút ra cắm lại. |
| **Bước 2: Kết nối mạng (WiFi / LAN RJ45 / USB-RNDIS)** | • **Lưu ý phần cứng:** Bo `Luckfox Pico Pro / Max` (`72 × 21 mm`) **không có sẵn chip WiFi trên bo** (chỉ có cổng `RJ45` và `USB-C`; riêng mã `Luckfox Pico Ultra W` mới có sẵn chip WiFi 6).<br>• **Cách A — Máy tính giao tiếp qua WiFi (Khuyên dùng khi vận hành):** Cắm dây mạng từ cổng `RJ45` của Luckfox vào **Cục phát WiFi (Router / WiFi Repeater đặt ở góc máy)**. Laptop/PC của bạn bắt **WiFi** vào cùng cục phát đó -> gõ IP nội bộ của bo (ví dụ `192.168.1.93`) vào `LAK Studio` là điều khiển và xem Camera không dây 100%!<br>• **Cách B — Qua cáp USB-C RNDIS (Nhanh nhất khi nạp/test trên bàn):** Cắm USB-C vào PC -> đặt IPv4 tĩnh cho card mạng RNDIS trên Windows là `172.32.0.100`, Subnet `255.255.0.0` (bo có IP `172.32.0.93`).<br>• **Cách C — Gắn USB WiFi rời cho Pico Pro/Max:** Vào `luckfox-config` đổi `USB -> Host Mode`, cắm cáp `USB-C OTG` + USB WiFi (chip có driver trong Kernel như `RTL8723/RTL8188`). | Mở PowerShell trên PC gõ:<br>`ping 192.168.1.93` *(qua WiFi)*<br>hoặc `ping 172.32.0.93` *(qua USB)*<br>Đăng nhập SSH:<br>`ssh root@<IP_BO>`<br>*(Mật khẩu: `luckfox`)* | `ping` thông suốt và đăng nhập được vào `[root@luckfox]#`. |
| **Bước 3: Mở khóa chân GPIO (`luckfox-config`)** | Mặc định một số chân `GPIO1_C4..D3` và `GPIO2_A0..A4` có thể được gán sẵn cho `PWM`, `SPI`, `UART` hoặc `I2C`. Trong SSH trên bo Luckfox, mở trình cấu hình ngoại vi để tắt các ngoại vi trùng chân, trả toàn bộ 13 chân về chế độ **GPIO thuần**: | Chạy trên SSH của Luckfox:<br>`luckfox-config`<br>-> Vào `Advanced Options` / `Compatible Devices` -> **Disable** `PWM`, `SPI0`, `UART3/4`, `I2S` nếu đang bật trên cụm chân `GPIO1_C/D` & `GPIO2_A` -> `Save & Reboot`. | Sau khi reboot, gõ thử bật đèn LED:<br>`echo 59 > /sys/class/gpio/export`<br>`echo out > /sys/class/gpio/gpio59/direction`<br>`echo 1 > /sys/class/gpio/gpio59/value` -> **Relay nhảy "tạch", đèn Ring LED sáng!** |
| **Bước 4: Kiểm tra Hình Ảnh Camera (`📷 Xem Cam`) ngay trên App!** | Trên Firmware Buildroot mặc định của Luckfox, dịch vụ **`rkipc`** tự động khởi chạy ngay khi bật nguồn và phát luồng video `SC3336 3MP` qua giao thức **RTSP**:<br>1. Mở ứng dụng **`LAK Studio`** trên PC (`LAK_Start_App.bat` hoặc `python run_lak_desktop.py`).<br>2. Trên thanh đầu trang, chọn **`🖥 Chip: Rockchip Luckfox RV1106`**. <br>3. Bấm nút **`📷 Xem Cam: TẮT`** để chuyển sang **`📷 Xem Cam: ĐANG MỞ`**! | • Nguồn cam mặc định tự điền: **`rtsp://172.32.0.93/live/0`** (nếu dùng dây mạng LAN thì đổi IP sang IP LAN của bo rồi bấm **`↻ Kết Nối`**).<br>• Bấm **`⛶ Toàn Khung Cam`** để phóng to toàn màn hình khung cam -> xoay nhẹ vành ống kính `SC3336` để lấy nét căng mặt rập ở cao độ `121.8 mm`. | Nhìn thấy hình ảnh thật từ camera `SC3336` mượt `20–25 FPS`, đường **Viền Dò Biên màu xanh lá** ôm sát mép phôi gỗ/nhựa! Khi kiểm tra xong có thể bấm **`✕ Tắt Cam`** bất cứ lúc nào. |
| **Bước 5: Đẩy Dịch Vụ Điều Khiển CNC lên Bo Luckfox (1 lệnh tự động)** | Để PC điều khiển trực tiếp 3 động cơ `Step 42`, `5× KW11-3Z-2` và `Relay LED` trên bo Luckfox với xung nhịp micro-giây mượt mà (không bị giật bởi độ trễ mạng):<br>• Nếu dùng **Luckfox Ubuntu** (có sẵn `gcc` / `python3`): chạy thẳng script PowerShell tự động trong thư mục `embedded_boards/`.<br>• Nếu dùng **Luckfox Buildroot `128MB`** (không có Python): biên dịch chéo file `embedded_boards/lak_rv1106_daemon.c` bằng GCC của SDK Luckfox rồi chạy cùng script đẩy lên bo. | Từ PowerShell trên PC:<br>`.\embedded_boards\deploy_to_board.ps1 -Board luckfox_rv1106 -HostIp 172.32.0.93`<br><br>*(Hoặc biên dịch chéo C daemon trước nếu dùng Buildroot thuần:* `arm-rockchip830-linux-uclibcgnueabihf-gcc -O2 -pthread embedded_boards/lak_rv1106_daemon.c -lm -o lak_rv1106_daemon` *rồi `scp` vào `/oem/usr/bin/`)* | Mở trình duyệt hoặc `curl http://172.32.0.93:8090/api/status` trả về JSON:<br>`{"ok":true, "board_id":"luckfox_rv1106", "state":"IDLE", ...}`. Dịch vụ `/etc/init.d/S99lak_agent` sẽ tự chạy mỗi lần bật điện máy CNC! |
| **Bước 6: Kết nối Bo Thực trong `LAK Studio` & Quét Xuất `DXF / DWG 1:1`** | 1. Trong `LAK Studio`, bấm **`⚙ Cài Đặt`** -> chọn Chế độ điều khiển: **`Kết nối Bo Thực qua USB-RNDIS / LAN (remote_board)`**, nhập IP bo (`172.32.0.93` hoặc IP LAN), bấm **`🔌 Test Kết Nối Bo`** -> **`💾 Lưu Cấu Hình`**.<br>2. Bấm **`🏠 HOME TOÀN MÁY`** để căn vuông góc 2 trục `Y1/Y2` về `(0, 0)`.<br>3. Nhập **Khổ Rập (`Rộng × Dài mm`)** -> bấm **`🔲 Dạo Khung`** kiểm tra phôi nằm gọn trong bao quét.<br>4. Bấm **`▶ BẮT ĐẦU QUÉT REALTIME`** -> kiểm tra kích thước thực đo -> bấm **`✓ XÁC NHẬN BIÊN DẠNG OKEI`** -> xuất **`📐 DXF (1:1)`** hoặc **`🏗 DWG (1:1)`**! | • Độ chính xác cơ khí: `80.0 steps/mm` (`0.0125 mm/vi bước`).<br>• Sai số khép kín biên dạng đạt `< 0.15 mm`. | Bản vẽ `.dxf` / `.dwg` lưu trong thư mục `lak_exports/` mở thẳng trên AutoCAD / Corel / Illustrator đúng chuẩn milimét `1:1`. |

---

## BẢNG 4 — BẢNG TRA CỨU XỬ LÝ NHANH SỰ CỐ (TROUBLESHOOTING LUCKFOX RV1106)

| Hiện tượng gặp phải | Nguyên nhân phổ biến | Cách khắc phục triệt để |
| :--- | :--- | :--- |
| Bấm **`📷 Xem Cam`** nhưng chỉ hiện `[MÔ PHỎNG — Chưa cắm Cam thực]` | 1. Chưa đặt IP RNDIS `172.32.0.100` trên card mạng USB của Windows.<br>2. Cáp dẹt `20-pin` của camera `SC3336` cắm ngược mặt đồng hoặc lỏng lẫy ZIF.<br>3. Dịch vụ `rkipc` trên bo bị tắt. | 1. Kiểm tra `ping 172.32.0.93` thông trước.<br>2. Tắt nguồn, kiểm tra lại mặt tiếp điểm đồng cáp `20-pin`.<br>3. SSH vào bo gõ `ps \| grep rkipc` (nếu chưa chạy thì gõ `rkipc &`) rồi bấm **`↻ Kết Nối`** trên thanh Camera của App. |
| Xuất lệnh `echo 54 > /sys/class/gpio/export` báo `Device or resource busy` | Chân GPIO đó đang bị Device Tree gán cho `PWM` hoặc `SPI` màn hình. | Chạy `luckfox-config` trên SSH -> tắt `PWM` / `SPI` / `UART` phụ trên chân đó -> `reboot`. |
| Công tắc hành trình `[KW11-3Z-2]` luôn báo chạm (`KW11: Y1-HOME...`) dù chưa đụng cữ | Chưa đấu dây vào chân **`NC` (Normally Closed)** hoặc quên trở kéo lên `10 kΩ -> 3V3`. | Đấu đúng 2 chân **`COM -> GND`** và **`NC -> GPIO (+ trở 10kΩ lên 3V3)`**. Khi nhả công tắc, chân `NC` nối thông xuống `GND` đọc mức `0` (`OK`); khi đụng con lăn (hoặc tuột dây!), tiếp điểm hở ra kéo lên `3.3V` đọc mức `1` (`Báo chạm an toàn`). |
| Hình Camera bị ngược trái-phải hoặc trên-dưới so với chiều chạy trục X, Y | Chiều xoay gá lắp module camera `24 × 24 mm` trong hộp `04E`. | Bật **`📷 Xem Cam`** -> tích chọn **`Lật Ngang`** hoặc **`Lật Dọc`** ngay trên thanh công cụ Camera của `LAK Studio` (tự động lưu vào cấu hình). |
