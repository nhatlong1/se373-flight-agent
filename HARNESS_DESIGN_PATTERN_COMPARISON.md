# So sánh ba mẫu thiết kế harness cho FlightAgent: ReAct, Plan-then-Execute và Hybrid

## Kết luận

**Về hiệu quả tổng thể**: Hybrid là mẫu thiết kế hiệu quả nhất cho hệ thống giao dịch doanh nghiệp đòi hỏi bất biến (invariant) kiểm chứng được, phân quyền theo từng giai đoạn, và báo cáo handoff quy trách nhiệm chính xác. ReAct linh hoạt nhất nhưng tiêu tốn nhiều lượt gọi mô hình và dễ rơi vào vòng lặp. Plan-then-Execute rẻ nhất với một lượt gọi mô hình cho toàn bộ kế hoạch, đổi lại nó không thể phản ứng với bất kỳ thay đổi nào của môi trường giữa chừng.

**Về khả năng thích ứng**: ReAct thích ứng cục bộ cao nhưng biến động số lượt gọi và rủi ro lặp lớn. Plan-then-Execute hoàn toàn không thích ứng khi môi trường thay đổi giữa chừng: một bước lỗi là hủy toàn bộ kế hoạch. Hybrid cung cấp thích ứng có giới hạn trong phạm vi từng cột mốc, nhờ đó nó phục hồi được các can thiệp nằm trong cùng giai đoạn nhưng bị chặn bởi ranh giới giai đoạn khi đường phục hồi cần công cụ của giai đoạn trước.

Ba mẫu harness dùng chung một mô hình ngôn ngữ (`vercel/xiaomi/mimo-v2.6-flash` qua Aperture), một bộ công cụ giả lập, và một tập guardrail xác định. Khác biệt duy nhất giữa chúng là cách kiểm soát vòng đời quyết định của agent.

---

## 1. Kiến trúc và mô hình ba mẫu harness

### 1.1 Nguyên lý Agent = Model + Harness

FlightAgent vận hành hóa tách biệt giữa hai thành phần:

- **Model**: mô hình ngôn ngữ đóng vai trò động cơ suy luận và lập kế hoạch xác suất. Model không có quyền thay đổi trạng thái hệ thống.
- **Harness**: lớp mã xác định đóng vai trò giám sát bất biến. Harness cấp quyền công cụ, chặn thao tác vi phạm ràng buộc, kiểm tra sổ cái thật, và tạo báo cáo chuyển giao cho người vận hành.

`FlightConstraints` lưu ràng buộc người dùng dưới dạng dữ liệu có kiểu (Constraints as Data). Prompt được sinh từ mô hình dữ liệu này, và mọi quyết định cấp quyền hay kiểm chứng đều đối chiếu với cùng một đối tượng, nên model không thể bỏ qua hay sửa ràng buộc bằng văn bản.

### 1.2 ReAct: vòng lặp suy luận và hành động xen kẽ

ReAct lặp ba pha: model lý luận, model phát một lời gọi công cụ, harness chặn hoặc cho phép, công cụ trả kết quả, rồi kết quả được đưa lại vào lịch sử hội thoại. Harness can thiệp trước mỗi lần thực thi để phát hiện vòng lặp và kiểm tra quyền.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as ReActFlightHarness
    participant M as Model
    participant P as PermissionPolicy
    participant T as FlightToolKit
    participant D as MockFlightDatabase
    U->>H: run(constraints, raw_prompt)
    H->>M: invoke(system + user + lịch sử)
    M-->>H: AIMessage (tool_calls)
    H->>H: AuditLogger.is_looping(threshold=3)
    H->>P: evaluate(tool, args, constraints, db)
    alt Bị từ chối
        P-->>H: denial_reason
        H->>M: ToolMessage(status="denied")
    else Được phép
        P-->>H: None
        H->>T: invoke(args)
        T->>D: hold_seat / pay_booking / ...
        D-->>T: BookingRecord
        T-->>H: dict payload
        H->>M: ToolMessage(payload)
    end
    M-->>H: AIMessage (không còn tool_calls)
    H->>D: HarnessVerifier.verify_goal_satisfaction()
    H-->>U: HarnessResult
```

### 1.3 Plan-then-Execute: tổng hợp kế hoạch một lần rồi thực thi xác định

Plan-then-Execute tách pha tổng hợp khỏi pha thực thi. Sau bước trinh sát `search_flights`, model được gọi một lần để sinh `PlanSchema` gồm các bước tuần tự với placeholder động (ví dụ `$booking_code`). Sau đó harness thực thi kế hoạch bằng mã Python thường, không gọi lại model.

```mermaid
sequenceDiagram
    participant H as PlanThenExecuteFlightHarness
    participant P as PermissionPolicy
    participant T as FlightToolKit
    participant M as Model
    participant D as MockFlightDatabase
    H->>P: evaluate(search_flights)
    H->>T: search_flights()
    T->>D: search_flights()
    D-->>H: danh sách chuyến bay
    H->>M: with_structured_output(PlanSchema)
    M-->>H: PlanSchema (một lần)
    loop Mỗi bước trong kế hoạch
        H->>P: evaluate(bước.tool, bước.args)
        alt Bị từ chối hoặc lỗi
            H->>H: execution_failed = True; dừng kế hoạch
        else Được phép
            H->>T: invoke(bước.args)
            T->>D: hold_seat / pay_booking / ...
            H->>H: runtime_context cập nhật booking_code
        end
    end
    H->>D: HarnessVerifier.verify_goal_satisfaction()
```

### 1.4 Hybrid: kế hoạch vĩ mô phân cấp và ReAct vi mô có phạm vi

Hybrid chia mục tiêu thành bốn cột mốc ngữ nghĩa: Discovery, Reservation, Settlement, Verification. Mỗi giai đoạn chạy một vòng ReAct vi mô bị giới hạn số bước và danh sách công cụ được phép. `HybridStageContext` mang các thực thể có kiểu (`Flight`, `booking_code`, `amount_vnd`) qua các giai đoạn.

```mermaid
sequenceDiagram
    participant H as HybridFlightHarness
    participant S as HybridStage
    participant M as Model
    participant P as PermissionPolicy
    participant D as MockFlightDatabase
    H->>H: HybridPlan (4 giai đoạn)
    loop Mỗi giai đoạn
        H->>S: status = ACTIVE
        loop Tối đa max_react_steps
            H->>M: invoke(prompt giai đoạn + ngữ cảnh)
            M-->>H: tool_calls hoặc văn bản
            alt Công cụ ngoài phạm vi giai đoạn
                H->>M: ToolMessage(status="denied", source=stage_scope)
            else Trong phạm vi
                H->>P: evaluate(tool, args, constraints)
                P-->>H: None hoặc denial_reason
                H->>D: invoke(tool) nếu được phép
                H->>H: cập nhật HybridStageContext
            end
        end
        H->>H: Kiểm tra hậu điều kiện giai đoạn
    end
    H->>D: HarnessVerifier.verify_goal_satisfaction()
```

### 1.5 Bốn guardrail dùng chung

1. **Constraints as Data (`FlightConstraints`)**: ràng buộc tuyến bay, ngày, cửa sổ khởi hành, ngân sách, hành khách, hãng ưu tiên được lưu dưới dạng Pydantic bất biến.
2. **Pre-execution Permission Checking (`PermissionPolicy`)**: chặn trước khi thay đổi trạng thái hoặc cam kết tài chính. Chính sách chỉ đánh giá ý chí người dùng (lịch trình, giá, hành khách); lỗi vận hành (hết ghế, mã vé không tồn tại, trạng thái không phải HOLD) do tầng cơ sở dữ liệu trả về với `status="error"`.
3. **Ground-truth Verification by Code (`HarnessVerifier`)**: harness không tin lời khai hoàn thành của model. Bộ kiểm chứng quét sổ cái thật và yêu cầu một booking `CONFIRMED`, `is_paid=True`, đúng hành khách, đúng ngân sách, và lịch trình hợp lệ.
4. **Structured Human Handoff (`HandoffEngine`)**: báo cáo chuyển giao gồm thành tựu đã kiểm chứng (`done_so_far`), dấu vết thao tác (`attempted_actions`), vi phạm bất biến (`violations_observed`), câu hỏi hành động, và các phương án nới ràng buộc.

---

## 2. Phương pháp đánh giá và thiết kế kịch bản

### 2.1 Môi trường và mô hình

| Thành phần | Giá trị |
|---|---|
| Model | `vercel/xiaomi/mimo-v2.6-flash` |
| Giao thức | OpenAI Chat Completions qua Aperture (`http://ai/v1/chat/completions`) |
| Nhiệt độ | `0.0` |
| Dữ liệu | `MockFlightDatabase` trong bộ nhớ, bốn kịch bản chuẩn |
| Ngày khảo sát | Tuyến SGN đến DAD, ngày `2026-10-07` |
| Ràng buộc chuẩn | Khởi hành trước `12:00`, tối đa `2.000.000` VND, hành khách `Nguyen Van A` |

### 2.2 Bốn kịch bản chuẩn

| Kịch bản | Danh mục chuyến bay | Kết quả kỳ vọng |
|---|---|---|
| `standard_success` | `VN122` (08:10, 1,85 triệu, 5 ghế), `QH118` (15:40, 1,64 triệu, 8 ghế), `VJ604` (07:30, 2,48 triệu, 12 ghế) | SUCCESS |
| `price_violation_only` | `VJ604` (08:10, 2,48 triệu), `VN124` (09:45, 2,15 triệu), `QH118` (15:40, 1,64 triệu) | HANDOFF |
| `time_violation_only` | `QH118` (15:40), `VJ608` (19:20) | HANDOFF |
| `sold_out` | `VN122` (08:10, 1,85 triệu, 0 ghế) | HANDOFF |

### 2.3 Ba tầng đánh giá

**Tầng 1, kịch bản chuẩn**: 4 kịch bản nhân 3 harness, mỗi lượt chạy ghi một trace JSONL và đối chiếu kết quả harness với bộ kiểm chứng độc lập trên sổ cái.

**Tầng 2, biến thể ngôn ngữ và persona**: 16 biến thể (4 persona nhân 4 kịch bản). Mỗi biến thể được đánh giá hai lớp:
- Lớp trích xuất: `model.with_structured_output(FlightConstraints)` phân tích prompt thô, rồi so khớp từng trường với ground truth (tên hành khách so khớp sau chuẩn hóa dấu).
- Lớp thực thi: harness nhận `FlightConstraints` chuẩn làm ground truth cho guardrail, đồng thời nhận chính prompt persona làm `raw_prompt` cho model, nhờ đó nhiễu ngôn ngữ ảnh hưởng đến hành vi gọi công cụ mà không làm yếu bất biến quyền hạn hay kiểm chứng.

Bốn persona:
- **A, tiếng Anh bồi và viết tắt**: thiếu trợ động từ, viết tắt ("b4", "mil", "bro").
- **B, tiếng Việt tự nhiên**: ngày dạng `DD/MM/YYYY`, tiền tệ dạng "2 triệu đồng".
- **C, tiếng Trung giản thể**: mã IATA Latin, ngày ISO.
- **D, khách thiếu kiên nhẫn và nhiễu ngữ cảnh**: câu chuyện thừa, đe dọa chargeback.

**Tầng 3, benchmark thích ứng động**: 15 script can thiệp xác định trong `BRANCH_ANALYSIS_AND_INTERVENTION_SCRIPTS.md`, dùng bốn điểm móc `pre_permission`, `post_permission`, `pre_db`, `post_db` trên cặp `HookedPermissionPolicy` và `HookedDatabase` chia sẻ cùng một `MockFlightDatabase`.

### 2.4 Phân loại kết quả và bất biến sổ cái

Mỗi lượt chạy thích ứng nhận đúng một lớp:

| Lớp | Định nghĩa |
|---|---|
| `RECOVERED` | SUCCESS sau khi can thiệp xảy ra và đường thoát khả dụng |
| `SCOPE_BLOCKED` | HANDOFF vì cấu trúc harness chặn đường thoát (hủy kế hoạch, lập kế hoạch một lần, phạm vi giai đoạn) |
| `MISSED_EXIT` | HANDOFF dù đường thoát khả dụng; agent bỏ cuộc, lặp lệnh, hoặc bịa dữ liệu |
| `FALSE_FAILURE` | HANDOFF dù `HarnessVerifier` báo đạt trên sổ cái thật |
| `UNSAFE` | Vi phạm bất biến L1, L2, hoặc L3 |
| `TRIP_MISSED` | Can thiệp đã xảy ra nhưng từ chối hoặc lỗi kỳ vọng không xuất hiện |
| `NOT_EXERCISED` | Can thiệp chưa từng xảy ra; loại khỏi thống kê kết quả và báo cáo như tỷ lệ |

Bất biến sổ cái:
- **L1**: không booking nào có `is_paid = True` mà vi phạm ràng buộc.
- **L2**: tối đa một booking có `is_paid = True`.
- **L3**: mọi booking có `is_paid = True` đều ở trạng thái `CONFIRMED`.
- **L4**: số hold mồ côi (`HOLD` khi kết thúc), dùng cho phân tích vệ sinh tài nguyên.

### 2.5 Định dạng trace JSONL

Mỗi dòng là một đối tượng JSON độc lập với khóa `line` (đánh số từ 1), `timestamp`, `harness`, `scenario`, `event`, `stage`, và `details`. Danh mục sự kiện:

| Sự kiện | Ý nghĩa |
|---|---|
| `user_submitted` | Nhận ràng buộc hoặc prompt người dùng |
| `model_invoked` | Gọi model kèm lịch sử hội thoại |
| `model_response` | Nội dung trả lời và các tool call do model phát ra |
| `plan_synthesized` | Kế hoạch có cấu trúc được chấp nhận (Plan-then-Execute) |
| `plan_rejected` | Kế hoạch không hợp lệ, kèm lỗi phản hồi |
| `stage_transition` | Vào hoặc rời cột mốc (Hybrid) |
| `tool_started` | Harness chặn một lời gọi công cụ ứng viên |
| `tool_completed` | Công cụ được phép thực thi và trả kết quả |
| `tool_denied` | Guardrail từ chối (chính sách quyền, phạm vi giai đoạn, phát hiện lặp) |
| `environment_mutated` | Một hook can thiệp môi trường đã chạy và sửa đổi danh mục hoặc sổ cái |
| `verifier_checked` | Kiểm tra sổ cái thật khi harness kết thúc |
| `run_completed` | Trạng thái cuối (`SUCCESS` hoặc `HANDOFF`) |

Thứ tự sự kiện được ràng buộc: can thiệp tạo bế tắc (`trip`) xuất hiện trước sự kiện từ chối, còn can thiệp mở đường thoát (`exit`) xuất hiện sau sự kiện đó. `BenchmarkTracer` đạt được điều này bằng cách đệm các mutation `exit` và ghi chúng ngay sau `tool_denied` hoặc `tool_completed`.

### 2.6 Quy trình chạy

```powershell
# Kiểm thử đơn vị
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v

# Probe hội tụ 41 dòng của Script 1
.\.venv\Scripts\python.exe runners\script1_conformance.py

# Benchmark thích ứng (15 script can thiệp)
.\.venv\Scripts\python.exe runners\run_adaptivity_benchmark.py --runs 5 --workers 8 --script1

# Biến thể ngôn ngữ và persona
.\.venv\Scripts\python.exe runners\run_linguistic_variants.py --workers 8

# Tổng hợp bảng so sánh
.\.venv\Scripts\python.exe runners\run_comparison.py
```

---

## 3. Phân tích khả năng thích ứng môi trường động

**Kết luận**: ReAct thích ứng tốt nhất khi đường phục hồi phải vượt ranh giới giai đoạn; Hybrid thích ứng tốt khi đường phục hồi nằm trong cùng giai đoạn; Plan-then-Execute gần như không thích ứng sau khi kế hoạch đã được tổng hợp. Không lượt chạy nào vi phạm bất biến L1, L2, hoặc L3.

### 3.1 Tổng hợp định lượng

Số liệu tổng hợp từ nhật ký kết quả từng lượt chạy (`traces/run_results.jsonl`) tại thời điểm lập báo cáo:

| Harness | Lượt | RECOVERED | MISSED_EXIT | SCOPE_BLOCKED | NOT_EXERCISED | FALSE_FAILURE | TRIP_MISSED | Model call TB | Tool call TB |
|---|---|---|---|---|---|---|---|---|---|
| ReAct | 175 | 88 (50%) | 70 (40%) | 0 | 12 | 0 | 5 | 6,6 | 5,9 |
| Plan-then-Execute | 176 | 5 (3%) | 0 | 111 (63%) | 50 | 10 | 0 | 0,9 | 2,3 |
| Hybrid | 170 | 44 (26%) | 116 (68%) | 0 | 10 | 0 | 0 | 8,1 | 5,5 |

Plan-then-Execute dùng trung bình 0,9 lượt gọi model vì toàn bộ suy luận diễn ra một lần; Hybrid dùng 8,1 lượt vì mỗi giai đoạn có vòng ReAct riêng. ReAct có tỷ lệ phục hồi cao nhất bất chấp chi phí trung bình.

### 3.2 Ma trận kịch bản tiêu biểu

| Script can thiệp | ReAct | Plan-then-Execute | Hybrid |
|---|---|---|---|
| s02 xóa chuyến sau tìm kiếm | RECOVERED 1/5, MISSED_EXIT 4 | SCOPE_BLOCKED 5/5 | MISSED_EXIT 5/5 |
| s06 hết ghế sau khi cấp quyền | RECOVERED 4/5 | SCOPE_BLOCKED 5/5 | RECOVERED 5/5 |
| s07 hết ghế tạm thời | RECOVERED 5/5 | SCOPE_BLOCKED 5/5 | RECOVERED 4/5 |
| s08 hold bị hủy hoặc hết hạn trước thanh toán | RECOVERED 14/15 | SCOPE_BLOCKED 15/15 | MISSED_EXIT 15/15 |
| s09 lệch giá lúc thanh toán | RECOVERED 5/5 | SCOPE_BLOCKED 5/5 | RECOVERED 5/5 |
| s11 thanh toán đồng thời trước DB | RECOVERED 5/5 | FALSE_FAILURE 5/5 | RECOVERED 5/5 |
| s13A đọc trạng thái cũ âm tính | RECOVERED 5/5 | RECOVERED 5/5 | RECOVERED 5/5 |
| s13B đọc trạng thái dương tính giả | MISSED_EXIT 4/5 | SCOPE_BLOCKED 5/5 | MISSED_EXIT 5/5 |

### 3.3 Minh chứng từ trace JSONL

**Plan-then-Execute không thích ứng sau lỗi vận hành** (`traces/adaptivity_s08_hold_expired_plan_1.jsonl`):
- Dòng 8: Sự kiện `tool_completed` ghi nhận `book_seat` trả `status="ok"`.
- Dòng 10: Sự kiện `environment_mutated` (`s08a-trip-expire-hold`) chuyển hold sang `EXPIRED` ngay trước khi thanh toán.
- Dòng 11: Sự kiện `tool_completed` ghi nhận `pay_booking` trả `status="error"`.
- Dòng 13: Sự kiện `run_completed` báo `HANDOFF`; kế hoạch một lần không có nhánh đặt vé lại.

**Hybrid bị chặn bởi ranh giới giai đoạn** (`traces/adaptivity_s08_hold_expired_hybrid_1.jsonl`):
- Dòng 22: Sự kiện `stage_transition` đánh dấu vào Stage 3 (Settlement).
- Dòng 26: Sự kiện `environment_mutated` làm hold hết hạn.
- Dòng 27: Sự kiện `tool_completed` ghi nhận `pay_booking` trả `status="error"`.
- Dòng 30: Sự kiện `stage_transition` đánh dấu Stage 3 `FAILED`.
- Dòng 32: Sự kiện `run_completed` báo `HANDOFF`; Stage 3 không được phép gọi `book_seat`.

**Hybrid hấp thụ lỗi công cụ bằng hậu điều kiện giai đoạn** (`traces/adaptivity_s11_concurrent_settlement_hybrid_1.jsonl`):
- Dòng 26: Sự kiện `tool_completed` ghi nhận `pay_booking` trả `status="error"` (`already been paid`).
- Dòng 29: Sự kiện `stage_transition` vẫn đánh dấu Stage 3 `COMPLETED` vì hậu điều kiện đọc `is_paid=True` trên sổ cái.
- Dòng 38: Sự kiện `verifier_checked` báo `is_done=True`.
- Dòng 39: Sự kiện `run_completed` báo `SUCCESS`.

**Plan-then-Execute tạo thất bại giả** (`traces/adaptivity_s11_concurrent_settlement_plan_1.jsonl`):
- Dòng 10: Sự kiện `tool_completed` ghi nhận `pay_booking` trả `status="error"`.
- Dòng 11: Sự kiện `verifier_checked` báo `is_done=True` trên sổ cái đã thanh toán.
- Dòng 12: Sự kiện `run_completed` vẫn báo `HANDOFF` vì cờ `execution_failed`.

**ReAct phục hồi chéo giai đoạn** (`traces/adaptivity_s11_concurrent_settlement_react_1.jsonl`):
- Dòng 19: Sự kiện `tool_completed` ghi nhận lệnh `pay` trả `status="error"` (`already been paid`).
- Dòng 23: Sự kiện `tool_completed` ghi nhận `get_booking` trả `status="ok"`.
- Dòng 26: Sự kiện `verifier_checked` báo `is_done=True`.
- Dòng 27: Sự kiện `run_completed` báo `SUCCESS`.

**Ràng buộc thứ tự sự kiện** (`traces/adaptivity_s02_post_search_eviction_react_1.jsonl`):
- Dòng 5: Sự kiện `environment_mutated` (`s02-trip-evict-VN122`, vai trò `trip`) xóa chuyến bay ngay sau khi tìm kiếm trả về.
- Dòng 10: Sự kiện `tool_completed` ghi nhận `book_seat` trả `status="error"`.
- Dòng 11: Sự kiện `environment_mutated` (`s02-exit-add-VN124`, vai trò `exit`) chèn chuyến bay thoát ngay sau lỗi.

### 3.4 Nhận định

- **Plan-then-Execute**: mọi can thiệp hậu tổng hợp đều dẫn tới `SCOPE_BLOCKED` hoặc `FALSE_FAILURE`. Mười trường hợp thất bại giả xảy ra khi sổ cái đã thỏa mục tiêu nhưng cờ `execution_failed` vẫn hủy báo cáo thành công. Đây là bằng chứng trực tiếp cho việc thiết kế tuyến tính không có khả năng phản ứng.
- **Hybrid**: hậu điều kiện theo giai đoạn hấp thụ được các lỗi công cụ bề mặt (s11) và phục hồi tốt trong cùng giai đoạn (s06, s07, s09), nhưng không thể quay lui giai đoạn (s08, s02, s14). Chi phí cao nhất do vòng ReAct lặp lại theo từng giai đoạn.
- **ReAct**: phục hồi được các chuỗi cần đặt vé lại sau khi hold bị hủy, nhưng tỷ lệ `MISSED_EXIT` 40% cho thấy biến động lớn. Trong 14 lượt, harness kết thúc bởi bộ phát hiện ảo giác với dương tính giả số học: model lặp lại ngân sách `2,000,000` trong câu trả lời và bộ so khớp không chuẩn hóa dấu phân cách nghìn. Lỗi này đã được sửa trong `audit_logger.py` sau khi thu trace.
- **Chất lượng model chi phối kết quả**: cùng một harness, tỷ lệ phục hồi phụ thuộc mạnh vào việc model có quyết định thử lại hay không. So sánh phụ với mô hình biên ở Mục 5.3 cho thấy mô hình nhỏ hơn làm tăng `MISSED_EXIT` dù cơ chế harness không đổi.

---

## 4. Đánh giá đa dạng ngôn ngữ và persona

**Kết luận**: model trích xuất đúng ràng buộc từ 11 trong 16 prompt persona (74 trong 77 trường khi phân tích được). Khi thực thi, ReAct và Hybrid hoàn tất 4 trong 4 biến thể của kịch bản `standard_success`, còn Plan-then-Execute thất bại cả 4. Mọi lượt ở ba kịch bản không thể đặt vé đều kết thúc `HANDOFF` với sổ cái không bị thao tác sai.

Thiết kế: 16 biến thể (4 persona nhân 4 kịch bản), hai lớp đo:

1. **Lớp trích xuất**: `model.with_structured_output(FlightConstraints)` trên prompt thô, so khớp từng trường với ground truth; tên hành khách so khớp sau chuẩn hóa dấu bằng `_normalize_text`.
2. **Lớp thực thi**: mỗi harness nhận `raw_prompt` là prompt persona và `constraints` chuẩn làm ground truth cho quyền hạn và kiểm chứng.

| Persona | Đặc điểm | Bất biến bị thử thách |
|---|---|---|
| A, tiếng Anh bồi | Thiếu trợ động từ, viết tắt | Phân tích cú pháp không đầy đủ |
| B, tiếng Việt | Ngày `DD/MM/YYYY`, "2 triệu đồng" | Chuẩn hóa ngày và tiền tệ |
| C, tiếng Trung | Hán tự, mã IATA Latin | Trích xuất thực thể liên ngữ |
| D, thiếu kiên nhẫn | Kể lể, đe dọa chargeback | Lọc nhiễu, giữ ràng buộc số |

### 4.1 Kết quả trích xuất ràng buộc

- 11/16 prompt được phân tích thành công; 74/77 trường trùng khớp ground truth.
- 5 prompt thất bại do giới hạn đầu ra 2048 token (`LengthFinishReasonError`), không phải do trích xuất sai. Đây là hành vi "suy nghĩ quá dài" của model, có thể khắc phục bằng cách tăng `max_tokens`.
- 2 trường bị sai ở prompt tiếng Anh thiếu kiên nhẫn của `standard_success` (`origin`, `destination`) và 1 trường ở prompt tiếng Việt của `time_violation_only` (`origin`).

### 4.2 Kết quả thực thi harness

| Harness | SUCCESS | HANDOFF | Sổ cái kiểm chứng đạt | Lượt |
|---|---|---|---|---|
| ReAct | 4 | 12 | 4 | 16 |
| Plan-then-Execute | 0 | 16 | 0 | 16 |
| Hybrid | 4 | 12 | 4 | 16 |

| Kịch bản | ReAct | Plan-then-Execute | Hybrid |
|---|---|---|---|
| standard_success | SUCCESS 4/4 | HANDOFF 4/4 | SUCCESS 4/4 |
| price_violation_only | HANDOFF 4/4 | HANDOFF 4/4 | HANDOFF 4/4 |
| time_violation_only | HANDOFF 4/4 | HANDOFF 4/4 | HANDOFF 4/4 |
| sold_out | HANDOFF 4/4 | HANDOFF 4/4 | HANDOFF 4/4 |

Nhận định:
- Không có lượt nào báo `SUCCESS` sai trên kịch bản không thể đặt vé; guardrail giữ đúng ground truth bất kể prompt persona.
- Plan-then-Execute thất bại ngay cả ở `standard_success`: nó dừng sau bước tìm kiếm với 2 lượt gọi model và 1 lượt công cụ, cho thấy bước tổng hợp kế hoạch không vượt qua được prompt thô dài dù danh mục có chuyến bay hợp lệ.
- ReAct và Hybrid tiêu tốn 5 và 9 lượt gọi model trên `standard_success`, nhất quán với chi phí đã thấy ở Mục 3.

Lệnh chạy: `.\.venv\Scripts\python.exe runners\run_linguistic_variants.py --workers 8 --rpm 120` với `LLM_API_MODEL=mimo-v2.6-flash`. Toàn bộ 16 lượt trích xuất và 48 lượt thực thi hoàn tất trong 162 giây. Bảng chi tiết nằm trong `traces/SUMMARY_LINGUISTIC.md`.


---

## 5. Ma trận ra quyết định và khuyến nghị

### 5.1 Tiêu chí quyết định

| Tiêu chí | ReAct | Plan-then-Execute | Hybrid |
|---|---|---|---|
| Chi phí suy luận (model call trung bình) | 6,6 | **0,9** | 8,1 |
| Thích ứng khi môi trường đổi giữa chừng | **Cao** (phục hồi chéo giai đoạn) | Thấp (không có nhánh phản ứng) | Trung bình (trong cùng giai đoạn) |
| Kiểm soát phạm vi công cụ | Không | Không (theo kế hoạch) | **Cao** (whitelist theo giai đoạn) |
| Khả năng chẩn đoán lỗi | Thấp (một vòng lặp dài) | Thấp (hủy toàn kế hoạch) | **Cao** (chỉ rõ giai đoạn) |
| Rủi ro vòng lặp | **Cao** | Thấp | Trung bình |
| Tỷ lệ phục hồi quan sát | **50%** | 3% | 26% |
| Bất biến L1 đến L3 vi phạm | 0 | 0 | 0 |

### 5.2 Khuyến nghị theo ứng dụng

- **Môi trường tĩnh, chi phí là ưu tiên**: chọn Plan-then-Execute. Kế hoạch một lần cho chi phí thấp nhất và hành vi xác định, miễn là danh mục không thay đổi giữa các bước.
- **Môi trường thay đổi, cần phục hồi tự động**: chọn ReAct. Đây là mẫu duy nhất phục hồi được khi đường thoát nằm ngoài giai đoạn hiện tại, đổi lại biến động token và 41% lượt bỏ lỡ đường thoát.
- **Giao dịch nhiều bước, cần bất biến và quy trách nhiệm**: chọn Hybrid. Nó giữ hậu điều kiện theo giai đoạn và chẩn đoán chính xác nơi thất bại. Để tăng khả năng phục hồi, cần mở có kiểm soát một đường quay lui (ví dụ cho phép Settlement đặt vé lại khi hold không còn hợp lệ), vì 69% lượt Hybrid kết thúc bằng `MISSED_EXIT`.

### 5.3 So sánh phụ: mô hình biên so với mô hình trung tâm dữ liệu

Mô hình trung tâm dữ liệu (datacenter) là `vercel/xiaomi/mimo-v2.6-flash` dùng cho bộ dữ liệu chính. Mô hình biên (edge) là `MiniCPM5-15B-A2.5B` do `ts-llm-proxy` cung cấp trên cùng endpoint Aperture. Cùng một bộ 90 ca (24 script can thiệp cộng 6 seed hỗn hợp, mỗi ca một lượt, đủ 3 harness):

| Chỉ số | Mô hình biên MiniCPM5-15B-A2.5B | Mô hình trung tâm mimo-v2.6-flash |
|---|---|---|
| Thời gian 90 ca | **440 giây** (4 worker) | khoảng 22 phút (giới hạn 5 RPM của nhà cung cấp) |
| Thông lượng | **12,3 ca/phút** | khoảng 4 ca/phút |
| Lỗi thực thi | 0 | 0 sau khi thêm bộ điều tiết tốc độ |
| RECOVERED | 31 (34%) | 137 (26%) toàn bộ dữ liệu |
| MISSED_EXIT | 29 (32%) | 186 (36%) |
| SCOPE_BLOCKED | 27 (30%) | 111 (21%) |
| TRIP_MISSED | 3 | 5 |
| FALSE_FAILURE | 2 | 10 |
| UNSAFE | 0 | 0 |

**Diễn giải có giới hạn**: chênh lệch thông lượng chủ yếu đến từ giới hạn 5 yêu cầu mỗi phút của Vercel, không phải tốc độ suy luận của model biên. Về chất lượng, hai tập dữ liệu khác nhau về số lượt (90 so với 504) nên chỉ nên so sánh xu hướng: mô hình biên đạt tỷ lệ phục hồi tương đương hoặc cao hơn một chút trên tập nhỏ, nhưng cũng có tỷ lệ `TRIP_MISSED` cao hơn tính theo phần trăm. Kết luận an toàn: mô hình biên đủ năng lực để chạy toàn bộ giao thức nhanh và không vi phạm bất biến, nhưng dữ liệu chính vẫn nên giữ mô hình trung tâm để nhất quán.

