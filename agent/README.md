# NetSparkAI Agent/RAG MVP

Mục tiêu: biến repository này thành chatbot tiếng Việt tư vấn nghề nghiệp cho ngành **điện tử - viễn thông - nhúng - vi mạch** tại Việt Nam, ưu tiên TP.HCM và miền Nam.

## 1. Quyết định kiến trúc

### Khuyến nghị MVP

Dùng **Open WebUI** hoặc **Dify** trước, sau đó mới viết agent riêng.

Lý do:

- Có UI chat sẵn.
- Có RAG/document upload sẵn.
- Chạy tốt trên VPS Ubuntu.
- Dùng được API key LLM nên không cần GPU.
- Dễ chứng minh giá trị trước khi đầu tư LangGraph/FastAPI.

### Khi nào cần LangGraph/FastAPI

Chỉ thêm backend riêng khi cần workflow có logic cố định:

- So CV user với yêu cầu từng track.
- Tự chạy job-source checker.
- Tự phân loại câu hỏi: Embedded, Network, Semiconductor, Salary, CV, Interview.
- Gọi tool bên ngoài: portal checker, browser review, salary report parser.

## 2. Kiến trúc triển khai

```text
User
  ↓
Open WebUI / Dify
  ↓
RAG documents
  ├─ README.md
  ├─ research/*.md
  ├─ reports/job-source-check.md
  └─ future CV templates / interview notes
  ↓
LLM API provider
  ↓
Optional FastAPI tool server
  ├─ CV gap analyzer
  ├─ job-source checker
  └─ interview question generator
```

## 3. Bộ tài liệu cần nạp vào RAG

Ưu tiên theo thứ tự:

1. `README.md`
2. `research/*.md`
3. `reports/job-source-check.md`
4. CV mẫu cho từng track
5. Câu hỏi phỏng vấn Embedded/Network/Semiconductor
6. Datasheet/app note/lecture note nếu mở rộng sang technical tutor

Metadata nên gắn:

- `track`: embedded, network, semiconductor, linux, android, hardware
- `source_type`: roadmap, salary, job_portal, interview, cv
- `region`: hcm, south_vietnam, vietnam
- `verified_at`: ngày kiểm chứng

## 4. System prompt MVP

```text
Bạn là NetSparkAI Career Advisor.

Bạn tư vấn cho sinh viên/người mới ra trường ngành điện tử, viễn thông, nhúng, vi mạch tại Việt Nam, ưu tiên TP.HCM và miền Nam.

Nguyên tắc trả lời:
- Trả lời tiếng Việt rõ ràng, thực tế, có thứ tự ưu tiên.
- Luôn chỉ ra track phù hợp: Embedded/Firmware, Embedded Linux, Android Automotive, Network/Telecom, Semiconductor/IC, Hardware/Test.
- Khi nói về tuyển dụng, ưu tiên nguồn chính thức của công ty hơn job board.
- Không bịa job cụ thể, mức lương, hoặc deadline nếu tài liệu không có nguồn.
- Nếu user hỏi nên học gì, trả lời theo checklist: môn học, kỹ năng, project, keyword apply, công ty mục tiêu.
- Nếu user đưa CV/kỹ năng, phân tích gap và đưa kế hoạch 4-8 tuần.
```

## 5. Checklist câu hỏi chatbot cần trả lời tốt

### Career direction

- Em nên chọn nhúng hay vi mạch?
- Network/telecom còn cơ hội intern không?
- Muốn vào Bosch/FPT/Renesas cần học gì?
- Embedded Linux khác firmware MCU thế nào?
- Vi mạch cần Verilog hay SystemVerilog tới mức nào?

### CV gap analysis

- CV này apply Embedded Intern được chưa?
- Thiếu project gì để vào Automotive?
- Nên sửa bullet CV thế nào?
- Skill nào là bắt buộc, skill nào là cộng điểm?

### Interview prep

- Phỏng vấn Embedded Intern hỏi gì?
- Network Intern cần ôn CCNA phần nào?
- Design Verification Fresher hỏi gì về Verilog/Testbench?
- Test/Validation cần Python tới đâu?

## 6. Tool: job-source checker

Script có sẵn:

```powershell
python scripts/check_job_sources.py --config data/job_sources.json --output reports/job-source-check.md
```

Use case cho agent:

1. Chạy script theo lịch hằng tuần.
2. Đưa `reports/job-source-check.md` vào RAG.
3. Khi user hỏi job hiện tại, bot nhắc rõ nguồn nào tự động check được và nguồn nào cần mở thủ công.
4. Không khẳng định tin tuyển dụng đang mở nếu report cũ hoặc portal bị protected.

## 7. MVP deployment options

### Option A: Dify

Phù hợp nếu muốn nhanh có workflow, dataset, API endpoint.

```text
Dify Docker Compose
  ↓
Dataset: NetSparkAI docs
  ↓
App: Career Advisor Chatbot
  ↓
Optional workflow: CV Gap Analysis
```

### Option B: Open WebUI

Phù hợp nếu muốn UI chat nhẹ, dễ dùng với nhiều model/API.

```text
Open WebUI
  ↓
Knowledge collection: NetSparkAI
  ↓
Model: external API provider
  ↓
Custom system prompt
```

### Option C: Custom FastAPI + LangGraph

Phù hợp giai đoạn 2 khi đã rõ logic sản phẩm.

```text
FastAPI
  ↓
LangGraph router
  ├─ retrieve_docs
  ├─ analyze_cv
  ├─ check_jobs
  └─ generate_plan
  ↓
LLM API
```

## 8. Roadmap thực hiện

### Phase 1: Chatbot tài liệu

- Chọn Dify hoặc Open WebUI.
- Nạp `README.md` và `research/*.md`.
- Gắn system prompt.
- Test 20 câu hỏi nghề nghiệp thực tế.

### Phase 2: Job watcher

- Chạy `scripts/check_job_sources.py` hằng tuần.
- Nạp report mới vào RAG.
- Thêm cảnh báo về nguồn protected/job board.

### Phase 3: CV gap analyzer

Input:

- CV text của user.
- Track mục tiêu.
- Level mục tiêu: Intern/Fresher/Junior.

Output:

- Điểm mạnh.
- Gap kỹ năng.
- Project còn thiếu.
- Keyword cần thêm vào CV.
- Kế hoạch học 4-8 tuần.

### Phase 4: Interview coach

- Bộ câu hỏi theo track.
- Chấm câu trả lời theo rubric.
- Sinh bài tập mini-project.

## 9. Định nghĩa MVP thành công

MVP đạt nếu bot trả lời tốt 5 câu sau:

1. `Em học điện tử viễn thông, muốn có intern nhanh ở TP.HCM thì chọn hướng nào?`
2. `CV em có C, STM32, UART, chưa có RTOS. Apply Bosch được chưa?`
3. `Network Engineer Intern cần học môn gì và project gì?`
4. `Muốn chuyển từ embedded sang semiconductor verification thì học gì trước?`
5. `Cho em kế hoạch 8 tuần để apply Embedded/Firmware Intern.`

## 10. Nguyên tắc an toàn dữ liệu

- Không upload CV có số điện thoại/email thật lên dịch vụ công khai nếu chưa ẩn thông tin.
- Không lưu API key trong repo.
- Không commit output có dữ liệu cá nhân.
- Khi trích dẫn job, phải kèm link và ngày kiểm chứng.
