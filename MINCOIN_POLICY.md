# MINCOIN (MNC)
- Đơn vị kế toán nội bộ, KHÔNG phải tiền thật, không quy đổi, không phải tài sản mã hoá.
- Sổ cái bút toán kép, mỗi giao dịch nối băm với giao dịch trước và ký HMAC bằng khoá trong `state/ledger.key`. `verify()` kiểm chuỗi, chữ ký, số dư từng tài khoản và tổng bằng 0.
- Chỉ Central Bank phát hành vào Treasury qua `mnc_mint` (CFO đề nghị, phòng kiểm soát duyệt). Phát hành ban đầu: 1.000.000 MNC.
- Treasury cấp ngân sách phòng (20.000 MNC/kỳ cho phòng có Agent đang làm), trả lương, thưởng. Tiêu thụ tài nguyên AI ghi vào SINK.
- Không API nào sửa số dư trực tiếp; sửa tay trong DB bị `verify()` phát hiện. Ví Agent bị chấm dứt bị đóng băng.
- Lương: cơ bản theo cấp (5000/3000/2000/1200) x hệ số KPI (dưới 50%: 0,3; 50-69: 0,6; 70-89: 0,8; 90-100: 1,0; 101-120: 1,2; trên 120: 1,5) + thưởng giá trị + thưởng sáng kiến. Không có KPI có bằng chứng thì không có lương. Bằng chứng nói về token hay số cuộc chat bị từ chối.
