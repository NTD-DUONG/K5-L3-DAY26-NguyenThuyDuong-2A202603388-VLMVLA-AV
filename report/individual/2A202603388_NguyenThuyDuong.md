# Báo cáo Day 26 · Lái xe hai hệ có người giám sát · Nhánh AV

- Họ tên: Nguyễn Thùy Dương
- MSSV: 2A202603388
- Repo: [GitHub Day 26 AV](https://github.com/NTD-DUONG/K5-L3-DAY26-NguyenThuyDuong-2A202603388-VLMVLA-AV)

Các kết quả là **mô phỏng** trên AI20K-AV-SIM. Mỗi điều kiện dùng 5 seed trên mỗi tập được báo cáo. Tôi chọn cấu hình A và B riêng trên tuning theo thứ tự ưu tiên số lượt tới đích cao nhất, ít va chạm nhất rồi ít takeover nhất. Eval dùng để đánh giá.

Tôi chạy lại sau khi bổ sung bonus, sau đó chạy lại để sửa cách trả quyền khi thiếu kế hoạch cũ, thời điểm đếm hand-back và cách xử lý fallback khi kiểm lại kế hoạch. Các dự đoán ban đầu được giữ nguyên. Số liệu dưới đây lấy từ results.json và các CSV của lần chạy mới nhất.

## 0. Dự đoán so với kết quả

| TN  | Dự đoán                                                                                                                             | Kết quả đo                                                                                           | Đánh giá               | Giải thích                                                  |
| --- | ----------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ---------------------- | ----------------------------------------------------------- |
| A   | Khi hạ tau, số takeover có thể tăng vì nhiều đề xuất bất đồng sẽ bị từ chối.                                                        | Tuning, guard mặc định, hạ τ từ 0,6 xuống 0,2 làm takeover tăng từ 5,80 lên 8,20/lượt.               | Đúng trong so sánh này | Riêng takeover do bất định tăng từ 0,20 lên 5,40/lượt.      |
| B   | Khi tắt cổng bất định, guard kiểm tra làn và TTC có thể chặn đề xuất sai nhưng vẫn bỏ sót lỗi không vi phạm các điều kiện cảm biến. | Tuning, τ = ∞, số đề xuất lỗi được chạy giảm từ 12,80/lượt khi tắt guard xuống 4,60 với lane_ttc4.5. | Phù hợp                | Một hành động sai vẫn có thể thỏa điều kiện làn và TTC.     |
| C   | Khi độ trễ tăng, cổng tuổi quan sát bật có thể từ chối thêm đề xuất cũ và tăng thời gian người lái nắm quyền.                       | Eval, trễ 1 s, bật cổng làm tỷ lệ bước expert lái tăng từ 35% lên 83%.                               | Đúng ở độ trễ cao      | Kế hoạch có thể quá hạn trong lúc chờ phản hồi mới.         |
| E   | Sau takeover lúc bận, replan có thể giảm reject sau hand-back so với resume vì nó lấy đề xuất mới từ quan sát hiện tại.             | Eval lúc bận, số reject sau hand-back giảm từ 9,60 xuống 2,60/lượt khi chuyển từ resume sang replan. | Đúng                   | Kế hoạch mới tránh dùng lại quan sát trước lúc ép takeover. |

## 1. Độ bất định và thiết kế guard (TN A, B)

Trên tuning, mỗi ô ghi số lượt tới đích và va chạm trên 5 lượt, sau đó là takeover trung bình mỗi lượt. Độ trễ 0,5 s, trả quyền bằng replan. A bật guard mặc định, B tắt cổng bất định.

| τ    | ∞          | 0,6        | 0,4        | 0,2        |
| ---- | ---------- | ---------- | ---------- | ---------- |
| TN A | 5/0 · 5,80 | 5/0 · 5,80 | 4/1 · 6,00 | 5/0 · 8,20 |

| Guard | none       | contract   | lane       | lane_ttc1.5 | lane_ttc3  | lane_ttc4.5 |
| ----- | ---------- | ---------- | ---------- | ----------- | ---------- | ----------- |
| TN B  | 2/3 · 0,00 | 2/3 · 1,40 | 5/0 · 5,60 | 5/0 · 5,80  | 5/0 · 5,80 | 5/0 · 5,80  |

- τ được chọn: 0,6. Trên 5 seed eval: tới đích 5/5, va chạm 0/5, takeover/lần 7,00.
- Guard được chọn: lane. Trên 5 seed eval: tới đích 5/5, va chạm 0/5, takeover/lần 6,40.

Trên tuning, τ = 0,6 hòa với ∞ ở cả ba tiêu chí. Hàm choose ưu tiên giá trị nhỏ hơn khi hòa. Trong B, lane có ít takeover nhất trong nhóm đạt 5/5.

Với τ = ∞ trên 434 đề xuất tuning, AUROC chung là 0,59. Lỗi unsure (35 mẫu) có AUROC 0,91 vì các phiếu thường bất đồng. Lỗi confident (45 mẫu) có AUROC 0,32 vì các phiếu có thể cùng chọn sai. Guard lane có thể phát hiện yêu cầu đổi sang làn không tồn tại hoặc bị chiếm. Guard có TTC còn kiểm tra nguy cơ đuổi kịp xe trước. Kiểm tra hợp đồng đơn thuần vẫn cho qua các lệnh đúng định dạng trong những tình huống này.

## 2. Độ trễ và cổng tuổi quan sát (TN C)

Với τ = 0,4, replan và ngưỡng tuổi 1,5 s, mỗi ô ghi số lượt tới đích / va chạm / timeout trên 5 lượt, sau đó là takeover/lượt.

| Độ trễ | Tuning, cổng tắt | Tuning, cổng bật | Eval, cổng tắt | Eval, cổng bật |
| ------ | ---------------- | ---------------- | -------------- | -------------- |
| 0,25 s | 5/0/0 · 7,40     | 5/0/0 · 7,40     | 4/0/1 · 10,40  | 4/0/1 · 10,40  |
| 0,5 s  | 4/1/0 · 6,00     | 4/1/0 · 6,00     | 5/0/0 · 7,40   | 5/0/0 · 7,40   |
| 1 s    | 4/1/0 · 3,40     | 3/0/2 · 17,00    | 4/1/0 · 3,80   | 3/1/1 · 15,00  |
| 2 s    | 4/1/0 · 3,40     | 5/0/0 · 1,00     | 4/1/0 · 1,60   | 5/0/0 · 1,00   |

Cổng bắt đầu làm thay đổi kết quả ở **1 s**. Khi phản hồi đến, quan sát đã có tuổi 1 s. Nếu kế hoạch chạy thêm hơn 0,5 s trước khi được thay thế, tuổi vượt 1,5 s. Trên eval, bật cổng làm takeover tăng từ 3,80 lên 15,00/lượt và tỷ lệ bước expert lái tăng từ 35% lên 83%. Số va chạm vẫn là 1/5 và phát sinh một timeout. Thời gian trung bình của các lượt tới đích tăng từ 49,68 lên 59,80 s, với số lượt thành công khác nhau (4 và 3).

Ở **2 s**, phản hồi đã quá hạn ngay khi đến. Trên eval, bật cổng giảm va chạm từ 1/5 xuống 0/5 nhưng expert lái 96% số bước thay vì 25%. Thời gian tới đích trung bình tăng từ 48,84 lên 56,85 s. Chỉ một lần tiếp quản kéo dài cũng có thể khiến expert lái gần hết hành trình.

## 3. Trao quyền và dữ liệu (TN E)

Eval với τ = 0,4, guard mặc định, trễ 0,5 s. Thời gian ép là 2 s sau khi xe khác cắt làn (bận) hoặc từ giây thứ 2 (vắng). Hai cột cuối là trung bình mỗi lượt.

| Lúc ép   | handback | Tới đích / va chạm / timeout | Takeover/lần | Reject sau hand-back |
| -------- | -------- | ---------------------------- | ------------ | -------------------- |
| không ép | replan   | 5/5 · 0/5 · 0/5              | 7,40         | 2,80                 |
| bận      | replan   | 5/5 · 0/5 · 0/5              | 7,20         | 2,60                 |
| bận      | resume   | 4/5 · 0/5 · 1/5              | 13,80        | 9,60                 |
| vắng     | replan   | 5/5 · 0/5 · 0/5              | 8,00         | 2,80                 |
| vắng     | resume   | 4/5 · 0/5 · 1/5              | 14,40        | 10,40                |

Lúc bận, replan giảm 6,60 takeover và 7,00 reject/lượt so với resume. Lúc vắng, mức giảm tương ứng là 6,40 và 7,60. Đối chứng không ép có 7,40 takeover/lượt, nằm giữa hai mức 7,20 và 8,00 của replan khi ép. Cả năm điều kiện eval đều không ghi nhận va chạm. Mỗi điều kiện resume có một timeout.

Sau 2 s, kế hoạch cũ đã vượt ngưỡng tuổi 1,5 s. Khi resume dùng lại kế hoạch đó, guard có thể yêu cầu takeover ngay ở bước kế tiếp. Trên eval, resume ghi nhận trung bình 4,80 lần từ chối do tuổi lúc bận và 5,60 lúc vắng, còn replan ghi nhận 0 ở cả hai. Replan chờ đề xuất mới qua hai cổng. Ít takeover chưa đủ để kết luận an toàn hơn. Trên tuning, đối chứng replan không ép có 6,00 takeover/lượt và 1 va chạm, còn replan lúc bận có 6,80 takeover/lượt và 0 va chạm.

Tệp frames.csv của seed tuning 962358065 (bận, replan) có **993 khung, 359 khung takeover và 7 đoạn**. Có thể lọc bằng is_takeover, nhóm theo segment_id và ghép action với timestamp để tạo đoạn trình diễn kiểu LeRobot. Nhãn authority cho biết ai điều khiển. Một số đoạn do thí nghiệm ép chuyển quyền nên gán mọi đoạn cho lỗi của policy sẽ tạo nhãn sai.

## 4. Giới hạn

1. **Hệ 2 (ToyVLM tiêm lỗi):** lỗi unsure, confident và contract được tạo theo xác suất đặt sẵn. AUROC và hiệu quả τ không đại diện cho VLM thật nhìn ảnh đường.
2. **Người lái (expert script):** expert dùng quy tắc ACC và kiểm khoảng trống nhất quán, không có sai sót hay thời gian phản xạ của người. tỷ lệ takeover không dự đoán trực tiếp khối lượng công việc của tài xế thật.
3. **Cảm biến và giao thông kịch bản:** perception là danh sách vật thể mô phỏng có nhiễu/rớt detection, còn xe khác chạy theo kịch bản và không phản ứng với xe ego. guard có thể hoạt động khác trong giao thông tương tác thực.
4. **Độ trễ đặt sẵn:** độ trễ cấu hình 0,25–2 s thay vì đo trên phần cứng. mốc thay đổi kết quả ở 1 s không phải ngưỡng đã xác nhận cho xe thật.

## 5. Bonus

### B+ · Giảm tốc trong làn

Trên 5 seed tuning với τ = ∞, mỗi cặp số ghi kết quả tắt → bật fallback.

| Guard       | Takeover/lượt | Fallback/lượt | Va chạm trên 5 | Timeout trên 5 |
| ----------- | ------------- | ------------- | -------------- | -------------- |
| contract    | 1,40 → 0,00   | 0 → 1,40      | 3 → 3          | 0 → 0          |
| lane        | 5,60 → 0,00   | 0 → 11,60     | 0 → 0          | 0 → 0          |
| lane_ttc1.5 | 5,80 → 0,00   | 0 → 11,60     | 0 → 0          | 0 → 0          |
| lane_ttc3   | 5,80 → 0,00   | 0 → 11,60     | 0 → 0          | 0 → 0          |
| lane_ttc4.5 | 5,80 → 0,00   | 0 → 11,80     | 0 → 0          | 0 → 0          |
| none        | 0,00 → 0,00   | 0 → 0,00      | 3 → 3          | 0 → 0          |

Với lane, fallback thay việc gọi expert bằng lệnh SLOW trong làn hiện tại. Số takeover giảm từ 5,60 xuống 0/lượt nhưng số đề xuất lỗi đã chạy tăng từ 4,60 lên 8,20/lượt. Với contract, cả hai chế độ vẫn có 3 va chạm vì fallback chỉ kích hoạt khi guard phát hiện vi phạm.

### D · Cửa sổ trước takeover

Trung bình trên 5 seed tuning, τ = 0,4, chỉ xét khung policy lái.

| W     | Precision | Recall |
| ----- | --------- | ------ |
| 0.5 s | 0,30      | 0,54   |
| 1 s   | 0,29      | 0,83   |
| 2 s   | 0,19      | 0,96   |
| 3 s   | 0,15      | 1,00   |

Mở rộng từ 1 lên 3 s tăng recall từ 0,83 lên 1,00 nhưng giảm precision từ 0,29 xuống 0,15. Guard có thể chặn lệnh sai trước khi thực thi, trong khi khung ngay trước đó vẫn chạy lệnh đúng. Cửa sổ dài vì vậy dễ đưa thêm hành động đúng vào tập cần sửa.

### F · Làm mượt khi đổi quyền

Trên 5 seed tuning với τ = 0,4, bảng ghi tổng số lần đổi quyền và trung bình các đỉnh jerk từng lượt (m/s³).

| Pha trộn | n_switch | Trong ±0,5 s quanh đổi quyền | Phần còn lại | Va chạm |
| -------- | -------- | ---------------------------- | ------------ | ------- |
| 0 s      | 59       | 138,17                       | 10,94        | 1/5     |
| 0,5 s    | 65       | 17,88                        | 10,56        | 0/5     |

Pha trộn lệnh cũ và mới trong 0,5 s giảm khoảng 87,1% jerk đỉnh trung bình quanh lúc đổi quyền. Số lần đổi quyền khác nhau nên đây là so sánh theo lượt. Với 5 seed, chênh lệch một va chạm chưa đủ để khẳng định pha trộn làm giảm rủi ro.

## Ghi nhận hỗ trợ

Tôi dùng ChatGPT/Codex để đọc yêu cầu lab, hỗ trợ sửa mã TODO 1–10 cùng ba hàm bonus, soạn báo cáo. Số liệu lấy từ results.json và các tệp CSV trong src/av/results/.

---

## Phụ lục · Báo cáo nhánh phụ Robot

**Nguyen Thuy Duong · 2A202603388 · Day 26**

AV là nhánh chính. Phụ lục này trình bày phần Robot làm thêm, gồm mô phỏng 2D bằng NumPy và tay Franka Panda trong MuJoCo. Mã nguồn nằm trong [solution.py của Robot](../../src/robot/robot_lab/solution.py). Các bảng dùng [results.json](../../src/robot/results.json) và [CSV Robot](../../src/robot/results/). Mỗi điều kiện có 5 seed trên mỗi tập được báo cáo. Số lần tiếp quản, số lỗi lọt và số bước là trung bình mỗi lượt.

**Kết quả nổi bật.** Khi khối bị dời 4 cm, tay Panda nhấc được khối trong 5/5 lượt eval với replan và 0/5 với resume. Trong mô phỏng 2D có expert và đích dời, cả hai cách đều tới đích 5/5, nhưng replan cần trung bình 19,6 bước so với 72,0 bước của resume.

### R0. Dự đoán trước thí nghiệm

| TN | Dự đoán đã ghi | Đối chiếu với số đo |
|---|---|---|
| A | Khi giảm ngưỡng tau, số lần takeover có thể tăng vì nhiều chunk có độ bất định cao bị từ chối, từ đó giúp giảm nguy cơ va chạm. | Đúng một phần. Trên tuning, hạ τ từ ∞ xuống 0,01 làm takeover tăng từ 0 lên 1,40/lượt. Cả hai đều có 0 va chạm. |
| B | Khi tăng biên an toàn margin, số va chạm có thể giảm do guard phát hiện các đoạn chuyển động gần vật cản sớm hơn, nhưng số lần takeover có thể tăng. | Đúng một phần. Trên tuning, tăng biên từ 0 lên 0,08 m làm takeover tăng từ 0 lên 1,20/lượt. Số va chạm giữ ở 0. |
| C | Guard kiểm tra toàn bộ thân tay robot có thể giảm va chạm với cột so với guard chỉ kiểm tra điểm cuối. Khi khối vật thể bị dịch chuyển, replan có thể tăng tỷ lệ gắp thành công nhờ cập nhật lại vị trí mục tiêu. | Tuning chưa phân biệt được hai guard theo va chạm. Kết quả C2 trên eval ủng hộ dự đoán về replan. |
| E | Khi mục tiêu bị dịch chuyển trong quá trình takeover, replan có thể đạt tỷ lệ tới đích cao hơn resume vì robot quan sát lại vị trí mục tiêu, nhưng có thể cần thêm bước chờ và chi phí tính toán. | Với expert trên eval, hai cách cùng đạt 5/5 khi đích dời. Replan cần ít bước hơn dù có thời gian chờ. TN E không đo riêng chi phí tính toán. |

### R1. Ngưỡng bất định và biên an toàn · A, B

Trong mô phỏng 2D, mỗi đề xuất gồm 8 bước. Guard kiểm tra cả đoạn nối hai vị trí vì hai đầu đoạn có thể ở ngoài vật cản trong khi đường đi cắt qua vật cản. Tỉ lệ tiêm lỗi là 0,30. A cố định biên 0,025 m. B tắt cổng bất định và chưa bật sửa chunk.

| TN · tuning | Tham số | Tới đích | Va chạm | Takeover/lượt | Lỗi lọt/lượt | Khoảng hở nhỏ nhất (m) |
|---|---|---:|---:|---:|---:|---:|
| A | τ = 0,01 | 5/5 | 0/5 | 1,40 | 0,00 | 0,010 |
| A | τ = 0,02 | 5/5 | 0/5 | 0,40 | 0,00 | 0,010 |
| A | τ = 0,05 | 5/5 | 0/5 | 0,40 | 0,00 | 0,010 |
| A | τ = ∞ | 5/5 | 0/5 | 0,00 | 0,40 | 0,010 |
| B | biên = 0 m | 5/5 | 0/5 | 0,00 | 0,40 | 0,010 |
| B | biên = 0,025 m | 5/5 | 0/5 | 0,00 | 0,40 | 0,010 |
| B | biên = 0,05 m | 5/5 | 0/5 | 0,60 | 0,40 | 0,010 |
| B | biên = 0,08 m | 5/5 | 0/5 | 1,20 | 0,40 | 0,056 |

Trên tuning, quy tắc chọn ưu tiên nhiều lượt tới đích, sau đó ít va chạm và ít takeover. A chọn **τ = ∞**. B chọn **biên 0 m** khi hòa với 0,025 m. Trên eval, mỗi cấu hình được chọn đạt 3/5 tới đích, 2/5 va chạm và 0,00 takeover/lượt. Khoảng hở nhỏ nhất của A là −0,00795 m. Kết quả eval cho thấy giới hạn của lựa chọn trên 5 seed tuning. Chưa có số eval của các cấu hình khác để kết luận chúng tốt hơn.

Ở A, bất đồng giữa 5 mẫu có thể báo hiệu đường đi phân tán trước khi guard phát hiện vi phạm. Tại τ = 0,02, số lỗi lọt trên tuning giảm từ 0,40 xuống 0 so với tắt cổng. Nếu các mẫu cùng sai, guard vẫn có thể phát hiện bước quá nhanh, quan sát cũ hoặc đường đi cắt vật cản. Ở B, tăng biên lên 0,08 m nâng khoảng hở nhỏ nhất từ 0,010 lên 0,056 m so với biên 0, nhưng số lỗi lọt vẫn là 0,40/lượt.

### R2. Tay Franka Panda · C và C2

| Thiết kế · tuning | Nhấc được khối | Va chạm | Takeover/lượt | Lỗi lọt/lượt |
|---|---:|---:|---:|---:|
| no_guard | 0/5 | 0/5 | 0,00 | 12,20 |
| point_guard | 5/5 | 0/5 | 14,80 | 2,20 |
| body_guard | 5/5 | 0/5 | 15,00 | 2,00 |
| body_guard_tau | 5/5 | 0/5 | 15,60 | 0,00 |

Trong ba thiết kế đạt 5/5 trên tuning, point_guard có ít takeover nhất. Trên eval, thiết kế này nhấc được khối 2/5, có 1 va chạm và 12,00 takeover/lượt. Guard điểm có thể bỏ sót phần thân nhô ra ngoài quỹ đạo điểm cuối. Ví dụ, nếu khoảng hở của một điểm là 2 cm và phần thân quanh điểm đó vươn thêm 3 cm về phía cột, khoảng hở thực là −1 cm. Đây là minh họa hình học. Cả bốn thiết kế đều có khoảng hở nhỏ nhất được ghi nhận là 0,099 m trên tuning, nên chưa thể xếp hạng theo va chạm.

**C2 · Khối dời 4 cm trong lúc dừng tay**

| Tập | Trả quyền | Nhấc được khối | Va chạm | Takeover/lượt | Bước/lượt |
|---|---|---:|---:|---:|---:|
| Tuning | resume | 0/5 | 0/5 | 16,60 | 319,0 |
| Tuning | replan | 4/5 | 0/5 | 20,60 | 447,8 |
| Eval | resume | 0/5 | 0/5 | 15,60 | 319,0 |
| Eval | replan | 5/5 | 0/5 | 22,00 | 471,8 |

Resume tiếp tục hướng đến vị trí cũ nên tay có thể khép kẹp hụt dù không va chạm. Replan quan sát lại khối và điều chỉnh đường tiếp cận. Trên eval, cách này cần thêm 152,8 bước và 6,40 lần tiếp quản mỗi lượt. Camera RGB-D dùng ngưỡng màu để ước lượng hình học. Ví dụ trong tài liệu lab, bán kính cột ước lượng 4,2 cm so với 3,0 cm thực trong mô phỏng có thể làm vùng cấm rộng thêm 1,2 cm.

### R3. Trao quyền và dữ liệu · E

Trên eval, τ = 0,02 và biên 0,05 m. Khi bật dịch chuyển, đích thay đổi 0,15 đơn vị trong lần tiếp quản đầu. Ba điều kiện expert đều có 0 va chạm và 0 timeout.

| handback | Đích dời | Operator | Tới đích | Takeover/lần | Lỗi/lượt | Số bước | Đoạn/lượt |
|---|---|---|---:|---:|---:|---:|---:|
| replan | không | expert | 5/5 | 1,40 | 0,00 | 17,6 | 1,40 |
| replan | có | expert | 5/5 | 1,60 | 0,00 | 19,6 | 1,60 |
| resume | có | expert | 5/5 | 2,00 | 1,60 | 72,0 | 1,40 |

Khi đích dời, resume giữ vị trí đích cũ nên policy có thể quay về hướng cũ sau khi expert sửa đường đi. Replan cập nhật đích, bỏ chunk trước và chờ 2 bước mỗi lần trả quyền, tương đương 40 ms ở 50 Hz. So với resume, replan giảm trung bình 52,4 bước và 0,40 lần tiếp quản mỗi lượt. So với đối chứng replan đích cố định, replan đích dời cần thêm 2 bước/lượt.

Các chu kỳ tiếp quản liên tiếp tạo thành một đoạn. Vì vậy resume có 2,00 lần tiếp quản nhưng chỉ 1,40 đoạn/lượt. Với dữ liệu kiểu LeRobot, có thể ghép từng bước với nhãn authority, lấy hành động từ hiệu hai vị trí liên tiếp và cắt theo khoảng [start, end). Cần giữ nhãn trigger và tách bước hold khỏi hành động expert để tránh học nhầm thời gian chờ thành động tác sửa lỗi.

### R4. Giới hạn của mô phỏng

1. **Policy.** Toy VLA dùng lỗi tiêm vào và tay Panda dùng quỹ đạo có nhiễu. Ngưỡng τ phụ thuộc phân bố lỗi này nên chưa thể áp dụng trực tiếp cho VLA thật.
2. **Detector.** Màu và độ sâu từ ảnh dựng có thể khác ảnh thực. Ước lượng bán kính quá nhỏ có thể khiến guard bỏ sót tiếp xúc.
3. **Operator.** Expert lập kế hoạch theo quy tắc. Tỷ lệ tới đích với expert có thể cao hơn khi người vận hành phản ứng chậm.
4. **Độ trễ.** Mô phỏng quy đổi thời gian thành số bước nguyên, nên ngay cả phép suy luận ngắn hơn một bước cũng có thể bị tính trễ cả bước.

### R5. Năm phần mở rộng

**D · Ensemble và ACC.** Trên tuning, ensemble 5 thành viên chạy 4 bước mỗi chu kỳ, không tiêm lỗi. Với τ = ∞, tỷ lệ chunk lỗi là 0,35. AUROC của bất đồng K = 5 đạt 0,51 và ACC một mẫu đạt 0,59. Thời gian suy luận trung vị trên CPU lần lượt là 0,091 và 0,048 ms. ACC có lợi thế về chi phí trong phép đo này, nhưng AUROC 0,59 vẫn cho thấy khả năng phân biệt hạn chế. Ở τ = 0,01, K = 5 có 0 lỗi lọt và 3,20 takeover/lượt, còn ACC có 0,60 lỗi lọt và 2,20 takeover/lượt.

**F · Jerk.** Trên 5 seed tuning với τ = 0,02, trung bình đỉnh sai phân bậc ba quanh 4 lần đổi quyền là 0,0719, cao hơn khoảng 52% so với 0,0473 ở 5 biên chunk thông thường. Số sự kiện còn ít. Phép đo này chưa đánh giá hiệu quả của blend_switch.

**G · Độ trễ.** Trên tuning, policy học được dùng τ = 0,02 và không tiêm lỗi. Cả sáu điều kiện đạt 5/5 tới đích, 0 va chạm và 0 timeout.

| Nguồn thời gian | Thời gian | Bước trễ | Takeover/lượt khi chạy 4 bước | Khi chạy 8 bước |
|---|---:|---:|---:|---:|
| Đối chứng | 0 ms | 0 | 1,80 | 1,00 |
| this_cpu, trung vị đo trên máy | 0,093 ms | 1 | 2,00 | 1,00 |
| smolvla_orin, giá trị tham khảo do lab cung cấp | 200 ms | 10 | 4,00 | 2,00 |

Ở 4 bước mỗi chu kỳ, cấu hình trễ 10 bước có 2,60 takeover do guard mỗi lượt so với 0,40 ở đối chứng. Khi quan sát cũ, đề xuất dễ bị guard từ chối. Giá trị 200 ms mô phỏng một mức trễ tham khảo của SmolVLA trên Jetson Orin Nano. Máy thực hiện bài chỉ đo thời gian suy luận EnsembleVLA trên CPU.

**Sửa chunk.** Trên tuning của B với τ = ∞, repair giữ phần đầu an toàn rồi thay các bước còn lại bằng bước đứng yên.

| Biên (m) | Takeover/lượt thường → sửa | Bước/lượt thường → sửa | Timeout thường → sửa |
|---|---:|---:|---:|
| 0 | 0 → 0 | 19,2 → 19,2 | 0 → 0 |
| 0,025 | 0 → 0 | 19,2 → 19,2 | 0 → 0 |
| 0,05 | 0,6 → 0,4 | 19,2 → 56 | 0 → 0 |
| 0,08 | 1,2 → 0,6 | 20,4 → 154 | 0 → 1 |

Ở biên 0,08 m, số lần tiếp quản giảm một nửa nhưng robot có thể dừng nhiều lần trước vật cản. Một lượt hết thời gian và chỉ 4/5 lượt tới đích.

**Operator có nhiễu.** Trên eval của E khi đích dời, thay expert bằng SurrogateOperator làm số lượt tới đích giảm từ 5/5 xuống 4/5 và va chạm tăng từ 0 lên 1 ở cả hai cách trả quyền. Với replan, takeover giữ ở 1,60/lượt và số bước tăng từ 19,6 lên 24,2. Với resume, takeover tăng từ 2,00 lên 2,40/lượt và số bước tăng từ 72,0 lên 85,4. Nhiễu và trễ phản ứng có thể làm giảm hiệu quả của lần tiếp quản.

### Ghi nhận hỗ trợ cho nhánh Robot

Tôi dùng ChatGPT/Codex để đọc đặc tả, hỗ trợ viết mã TODO 1–10 và các hàm bonus, gợi ý dự đoán, phân tích kết quả và soạn phụ lục. Tôi chạy các thí nghiệm với MSSV 2A202603388.
