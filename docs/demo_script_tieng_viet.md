# Bảng tên menu, nút tiếng Việt cho kịch bản demo

Dùng kèm [demo_script.md](demo_script.md) khi bật giao diện Odoo tiếng Việt. Vai, dữ liệu, kết quả phải thấy và thuyết minh vẫn xem ở kịch bản gốc; bảng này chỉ đổi tên menu, nút, trường và trạng thái.

Chữ tiếng Việt lấy từ Odoo 18.0-20260926 và các module `pl_*`, trên database tạm. Trang `/scan` và portal luôn là tiếng Việt nên không có trong bảng.

## Bật tiếng Việt

1. Bằng tài khoản quản trị: *Settings > General Settings > Languages > Add Languages*, chọn *Vietnamese / Tiếng Việt*.
2. Từng tài khoản demo: bấm avatar góc trên bên phải > *Preferences* > *Language*, chọn *Vietnamese / Tiếng Việt*, lưu.

`reset_demo_db.py` chép lại `pl_demo` từ `pl_demo_clean`, nên bật trên `pl_demo` thì reset xong phải bật lại.

## Dễ nhầm

- **Confirm** và **Validate** đều là **Xác nhận**.
- **Order** ở màn hình bổ sung hàng (bước 1) là **Đơn hàng**, có biểu tượng xe tải.
- **Approve Credit** (bước 7) chỉ ghi **Duyệt**.
- Nhóm menu **Jobs** (bước 10) bị Odoo dịch thành **Tuyển dụng**.
- **Create Backorder** (bước 11) là **Tạo đơn hàng tách kiện**.
- **Operations** và **Activities** đều là **Hoạt động**. Activities là biểu tượng đồng hồ ở góc trên bên phải.

## Menu

| Bước | Tiếng Anh | Tiếng Việt |
| --- | --- | --- |
| 1 | Inventory > Operations > Procurement > Replenishment | Tồn kho > Hoạt động > Mua sắm > Bổ sung hàng |
| 1, 2 | Purchase > Orders > Requests for Quotation | Mua hàng > Đơn hàng > Yêu cầu báo giá |
| 4 | Purchase > Orders > Purchase Orders | Mua hàng > Đơn hàng > Đơn mua hàng |
| 5, 6, 7, 8 | Sales > Orders > Quotations | Bán hàng > Đơn hàng > Báo giá |
| 8 | Inventory > Products > Lots / Serial Numbers | Tồn kho > Sản phẩm > Số lô/sê-ri |
| 9, 10 | Inventory > Delivery Planning > Delivery Plans | Tồn kho > Giao hàng > Kế hoạch giao hàng |
| 10 | Inventory > Operations > Jobs > Batch Transfers | Tồn kho > Hoạt động > Tuyển dụng > Lệnh chuyển hàng theo lô |
| 11 | Inventory > Operations > Transfers > Deliveries | Tồn kho > Hoạt động > Lệnh chuyển hàng > Giao hàng |
| 12 | Sales > To Invoice > Orders to Invoice | Bán hàng > Cần lập hoá đơn > Đơn hàng cần xuất hóa đơn |
| 13 | Invoicing > Customers > Invoices | Hóa đơn > Khách hàng > Hóa đơn |
| 13 | Invoicing > Customers > Payments | Hóa đơn > Khách hàng > Thanh toán |

## Nút, trường, trạng thái theo bước

| Bước | Loại | Tiếng Anh | Tiếng Việt |
| --- | --- | --- | --- |
| Đổi vai | Nút | Log out | Đăng xuất |
| 1 | Cột | Forecast, To Order | Dự báo, Cần đặt hàng |
| 1 | Nút | Order | Đơn hàng |
| 1 | Nút | Confirm Order | Xác nhận đơn hàng |
| 1, 2 | Trạng thái | To Approve | Cần phê duyệt |
| 2 | Nút | Approve Order | Phê duyệt đơn hàng |
| 2 | Trạng thái | Purchase Order | Đơn mua hàng |
| 2 | Nút | Receipt | Phiếu nhập kho |
| 2, 5, 8 | Trạng thái phiếu kho | Ready | Sẵn sàng |
| 3, 11 | Trạng thái phiếu kho | Done | Hoàn tất |
| 3 | Trường | Removal Date | Ngày loại bỏ |
| 4 | Nút | Create Bill | Tạo hóa đơn |
| 4 | Trường | Bill Date | Ngày hóa đơn |
| 4, 12 | Nút | Confirm | Xác nhận |
| 4, 13 | Nút | Pay | Thanh toán |
| 4, 13 | Trường | Journal: Bank, Cash | Sổ nhật ký: Ngân hàng, Tiền mặt |
| 4, 13 | Nút | Create Payment | Tạo thanh toán |
| 4, 13 | Trạng thái | Paid, Not Paid | Đã thanh toán, Chưa thanh toán |
| 4, 13 | Trường | Amount Due | Số tiền phải trả |
| 5, 7 | Biểu tượng | Activities | Hoạt động |
| 5 | Trường | Source, Salesperson | Nguồn, Nhân viên sales |
| 5, 6, 7, 8 | Nút | Confirm | Xác nhận |
| 5, 6, 7 | Trạng thái | Quotation, Sales Order | Báo giá, Đơn bán hàng |
| 6, 9 | Nút | New | Mới |
| 6 | Trường | Customer, Quantity | Khách hàng, Số lượng |
| 6, 8 | Nút | Delivery | Giao hàng |
| 7 | Trạng thái | Pending Credit Approval | Chờ duyệt công nợ |
| 7 | Việc | To-Do | Việc cần làm |
| 7 | Nút | Approve Credit | Duyệt |
| 8 | Hộp hỏi | Not Enough Stock | Thiếu hàng |
| 8 | Nút | Confirm Anyway, Back to Quotation | Vẫn xác nhận, Quay lại báo giá |
| 8 | Tab | Operations | Hoạt động |
| 8 | Cột | Remaining Shelf Life (%) | Hạn dùng còn lại (%) |
| 9 | Trường | Delivery Date, Warehouse | Ngày giao, Kho |
| 9 | Nút | Compute Routes | Lập tuyến |
| 9, 10 | Tab | Trips | Chuyến |
| 9 | Nút | Google Maps | Google Maps |
| 9 | Nút, trạng thái | Confirm, Confirmed | Xác nhận, Đã xác nhận |
| 9 (nếu lỗi) | Nút | Reset to Draft | Về nháp |
| 10 | Nút | Print | In |
| 10 | Bản in | Loading Sheet | Phiếu xếp hàng |
| 10 | Tab | Detailed Operations | Hoạt động chi tiết |
| 10 | Cột | From, Lot/Serial Number | Từ, Số lô/sê-ri |
| 10 | Trường | Picking Status = Picked | Trạng thái soạn = Đã soạn |
| 11 | Nút | Validate | Xác nhận |
| 11 | Nút | Create Backorder, No Backorder | Tạo đơn hàng tách kiện, Không có đơn hàng tách kiện |
| 12 | Nút | Create Invoice | Tạo hoá đơn |
| 12 | Nút | Create Draft | Tạo bản nháp |
| 13 | Trường | Due Date | Ngày đến hạn |

Câu thuyết minh nhắc *Bill Control = Received quantities* (bước 4) và *Invoicing Policy = Delivered quantities* (bước 12): trên màn hình tiếng Việt là *Theo số lượng đã nhận* và *Chính sách xuất hóa đơn = Số lượng đã giao*.
