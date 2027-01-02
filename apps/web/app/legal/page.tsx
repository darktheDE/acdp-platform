import type { Metadata } from "next";
import Link from "next/link";
import { BulletList, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "Trung tâm pháp lý" };

const DOCS = [
  { href: "/legal/disclaimer", title: "Tuyên bố từ chối trách nhiệm", desc: "Bản chất trang tổng hợp, giới hạn trách nhiệm, tự kiểm tra nguồn." },
  { href: "/legal/security-warnings", title: "Cảnh báo an toàn", desc: "Giả mạo xác minh Cloudflare/CAPTCHA, chuyển hướng sai, tên miền hết hạn, mã độc." },
  { href: "/legal/terms", title: "Điều khoản sử dụng", desc: "Quyền và nghĩa vụ khi dùng dịch vụ, hành vi bị cấm." },
  { href: "/legal/privacy", title: "Chính sách quyền riêng tư", desc: "Dữ liệu cá nhân, mục đích, quyền của chủ thể dữ liệu." },
] as const;

const FRAMEWORK = [
  ["Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 (hiệu lực 01/01/2026)", "Đồng ý xử lý, quyền chủ thể dữ liệu, thông báo sự cố, chuyển dữ liệu ra nước ngoài."],
  ["Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân", "Quy định chi tiết xử lý dữ liệu cá nhân, thông báo xử lý, đánh giá tác động."],
  ["Luật An ninh mạng số 116/2025/QH15 (hiệu lực 30/06/2026)", "Bảo đảm an ninh dữ liệu, cấm xâm phạm hệ thống, nghĩa vụ phối hợp gỡ thông tin vi phạm."],
  ["Luật Trí tuệ nhân tạo số 134/2025/QH15 (hiệu lực 01/03/2026)", "Minh bạch khi dùng AI: người dùng cần biết nội dung do AI tạo và con người giữ quyền giám sát."],
  ["Nghị định 147/2024/NĐ-CP về quản lý dịch vụ Internet và thông tin trên mạng", "Trách nhiệm đối với thông tin trên mạng, gỡ nội dung vi phạm, xác thực tài khoản mạng xã hội."],
  ["Luật Sở hữu trí tuệ", "Quyền tác giả, nhãn hiệu của BTC; trích dẫn ngắn có nguồn, mục đích phi thương mại."],
  ["Luật Bảo vệ quyền lợi người tiêu dùng 2023", "Thông tin trung thực; lưu ý cuộc thi thu phí, lừa đảo giả danh BTC."],
  ["Bộ luật Dân sự và Bộ luật Hình sự (các tội liên quan đến lừa đảo và tấn công mạng)", "Căn cứ xử lý hành vi giả mạo, chiếm đoạt tài sản, phát tán mã độc."],
] as const;

export default function LegalHubPage() {
  return (
    <LegalPage
      title="Trung tâm pháp lý"
      intro="Tập hợp toàn bộ văn bản pháp lý, chính sách và thông tin liên hệ của ACDP. ACDP là dự án học thuật phi thương mại, chưa được thẩm định bởi tổ chức tư vấn pháp lý."
    >
      <LegalSection heading="1. Văn bản của ACDP">
        <ul className="grid gap-3 sm:grid-cols-2">
          {DOCS.map((d) => (
            <li key={d.href} className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
              <Link href={d.href} className="font-semibold underline hover:text-[var(--color-brand-primary)]">
                {d.title}
              </Link>
              <p className="mt-1 text-xs text-[var(--color-text-muted)]">{d.desc}</p>
            </li>
          ))}
        </ul>
      </LegalSection>

      <LegalSection heading="2. Khung pháp luật Việt Nam liên quan">
        <p>Các văn bản dưới đây là căn cứ để ACDP soạn chính sách. Bạn nên kiểm tra văn bản gốc trên cổng thông tin pháp luật chính thức vì nội dung có thể được sửa đổi.</p>
        <ul className="space-y-2">
          {FRAMEWORK.map(([name, note]) => (
            <li key={name} className="rounded-md border border-[var(--color-border)] p-3">
              <p className="font-medium">{name}</p>
              <p className="text-xs text-[var(--color-text-muted)]">{note}</p>
            </li>
          ))}
        </ul>
      </LegalSection>

      <LegalSection heading="3. Sở hữu trí tuệ và nguồn dữ liệu">
        <BulletList
          items={[
            "Tên cuộc thi, logo, thể lệ và nội dung gốc thuộc về Ban tổ chức hoặc chủ sở hữu tương ứng.",
            "ACDP chỉ lưu bản tóm tắt và trích dẫn ngắn kèm liên kết tới nguồn, phục vụ nghiên cứu và tham khảo.",
            "Mã nguồn và giao diện ACDP là sản phẩm của nhóm phát triển; việc tái sử dụng cần được sự đồng ý của nhóm.",
            "Chủ sở hữu nội dung muốn chỉnh sửa hoặc gỡ bỏ có thể gửi yêu cầu theo mục 6.",
          ]}
        />
      </LegalSection>

      <LegalSection heading="4. Sử dụng trí tuệ nhân tạo">
        <BulletList
          items={[
            "Dữ liệu cuộc thi được thu thập tự động và trích xuất bằng mô hình ngôn ngữ; có thể sai hoặc thiếu.",
            "Câu trả lời của Trợ lý AI do máy tạo ra, kèm trích dẫn nguồn để người dùng tự đối chiếu. Đây không phải tư vấn chuyên môn.",
            "Quyết định đăng ký, nộp phí hay nộp hồ sơ là của người dùng; ACDP không ra quyết định thay người dùng.",
          ]}
        />
      </LegalSection>

      <LegalSection heading="5. An toàn và an ninh mạng">
        <BulletList
          items={[
            "Cấm tấn công, dò quét lỗ hổng trái phép, thu thập dữ liệu hàng loạt hoặc làm quá tải hệ thống.",
            "Nếu phát hiện lỗ hổng bảo mật, hãy báo riêng qua email liên hệ và cho chúng tôi thời gian hợp lý để xử lý trước khi công bố.",
            "ACDP không bao giờ yêu cầu người dùng chạy lệnh, cài phần mềm hay cung cấp mã OTP. Xem mục Cảnh báo an toàn.",
          ]}
        />
      </LegalSection>

      <LegalSection heading="6. Quy trình báo lỗi, gỡ nội dung và khiếu nại">
        <ol className="list-decimal space-y-1.5 pl-5">
          <li>Gửi email tới địa chỉ liên hệ bên dưới, ghi rõ đường dẫn trang ACDP liên quan, nội dung cần xử lý và lý do.</li>
          <li>Nếu bạn là BTC hoặc chủ sở hữu quyền, cung cấp bằng chứng về quyền sở hữu hoặc đại diện.</li>
          <li>Chúng tôi xác nhận đã nhận yêu cầu và xử lý trong thời gian sớm nhất có thể; nội dung sai hoặc nguy hại được tạm ẩn trong khi xác minh.</li>
          <li>Yêu cầu liên quan đến dữ liệu cá nhân sẽ được phản hồi trong thời hạn theo quy định pháp luật.</li>
          <li>Nếu chưa hài lòng, bạn có quyền khiếu nại tới cơ quan nhà nước có thẩm quyền về bảo vệ dữ liệu cá nhân.</li>
        </ol>
      </LegalSection>

      <LegalSection heading="7. Luật áp dụng và giải quyết tranh chấp">
        <p>
          Các văn bản của ACDP chịu sự điều chỉnh của pháp luật Việt Nam. Tranh chấp được ưu tiên giải quyết bằng thương lượng; nếu không đạt, đưa ra cơ quan có
          thẩm quyền tại Việt Nam.
        </p>
      </LegalSection>

      <LegalSection heading="8. Tuyên bố phạm vi">
        <p>
          ACDP được xây dựng cho mục đích học tập trong học phần của Khoa Công nghệ Thông tin, Trường Đại học Công nghệ Kỹ thuật TP.HCM. Dự án không đại diện cho
          nhà trường và không phải sản phẩm thương mại.
        </p>
      </LegalSection>
    </LegalPage>
  );
}
