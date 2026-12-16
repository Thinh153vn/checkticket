import asyncio
import html
import smtplib
from email.message import EmailMessage
from app.config import settings
from app.notifiers.base import AlertBatch, BaseNotifier


class GmailNotifier(BaseNotifier):
    def __init__(
        self,
        sender_email: str | None = None,
        app_password: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        self.sender_email = (sender_email if sender_email is not None else settings.gmail_user).strip()
        raw_pw = app_password if app_password is not None else settings.gmail_app_password
        self.app_password = raw_pw.replace(" ", "").strip()
        self.enabled = settings.gmail_enabled if enabled is None else enabled

    def is_configured(self) -> bool:
        return bool(self.enabled and self.sender_email and self.app_password)

    def _build_html(self, batch: AlertBatch) -> str:
        rows_html: list[str] = []
        for cand, reason, discount_pct in batch.items:
            ret_display = cand.return_date.isoformat() if cand.return_date else "Một chiều"
            disc_text = f"-{discount_pct:.1f}%" if discount_pct is not None else "-"
            link_html = (
                f'<a href="{html.escape(cand.booking_url)}" target="_blank">Đặt vé</a>'
                if cand.booking_url
                else "-"
            )
            rows_html.append(
                f"""
                <tr>
                  <td style="padding:8px;border:1px solid #ddd;">{html.escape(cand.airline)} ({html.escape(cand.source)})</td>
                  <td style="padding:8px;border:1px solid #ddd;">{html.escape(cand.origin)} → {html.escape(cand.destination)}</td>
                  <td style="padding:8px;border:1px solid #ddd;">{cand.depart_date.isoformat()} / {ret_display}</td>
                  <td style="padding:8px;border:1px solid #ddd;">{cand.stops}</td>
                  <td style="padding:8px;border:1px solid #ddd;"><b>{cand.normalized_price:,.0f} {html.escape(batch.currency)}</b> (gốc {cand.base_price:,.0f})</td>
                  <td style="padding:8px;border:1px solid #ddd;">{html.escape(disc_text)}</td>
                  <td style="padding:8px;border:1px solid #ddd;">{html.escape(reason)}</td>
                  <td style="padding:8px;border:1px solid #ddd;">{link_html}</td>
                </tr>
                """
            )

        return f"""
        <html>
          <body style="font-family:Arial,sans-serif;color:#222;">
            <h3>✈️ Cảnh báo vé giá tốt: {html.escape(batch.campaign_name)}</h3>
            <p>Phát hiện <b>{len(batch.items)}</b> lựa chọn đạt ngưỡng (giá đã chuẩn hóa theo cấu hình hành lý):</p>
            <table style="border-collapse:collapse;width:100%;font-size:13px;">
              <thead>
                <tr style="background:#f4f6f8;text-align:left;">
                  <th style="padding:8px;border:1px solid #ddd;">Hãng / Nguồn</th>
                  <th style="padding:8px;border:1px solid #ddd;">Chặng</th>
                  <th style="padding:8px;border:1px solid #ddd;">Ngày đi / về</th>
                  <th style="padding:8px;border:1px solid #ddd;">Điểm dừng</th>
                  <th style="padding:8px;border:1px solid #ddd;">Giá thực tế</th>
                  <th style="padding:8px;border:1px solid #ddd;">So với TB 7d</th>
                  <th style="padding:8px;border:1px solid #ddd;">Lý do</th>
                  <th style="padding:8px;border:1px solid #ddd;">Link</th>
                </tr>
              </thead>
              <tbody>
                {"".join(rows_html)}
              </tbody>
            </table>
          </body>
        </html>
        """

    def _send_smtp_sync(self, recipient: str, subject: str, html_body: str, plain_text: str) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.sender_email
        msg["To"] = recipient
        msg.set_content(plain_text)
        msg.add_alternative(html_body, subtype="html")

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(self.sender_email, self.app_password)
            server.send_message(msg)

    async def send_alert(self, batch: AlertBatch, recipient: str | None = None) -> bool:
        target_to = (recipient or self.sender_email).strip()
        if not self.is_configured() or not target_to or not batch.items:
            return False

        cheapest = min(item[0].normalized_price for item in batch.items)
        subject = f"[FlightHunter] {batch.campaign_name}: từ {cheapest:,.0f} {batch.currency} ({len(batch.items)} vé)"
        plain_lines = [f"Chiến dịch: {batch.campaign_name}"]
        for cand, reason, _ in batch.items:
            plain_lines.append(
                f"- {cand.airline} {cand.origin}->{cand.destination} {cand.depart_date}: {cand.normalized_price:,.0f} {batch.currency} ({reason})"
            )
        html_body = self._build_html(batch)
        plain_text = "\n".join(plain_lines)

        await asyncio.to_thread(self._send_smtp_sync, target_to, subject, html_body, plain_text)
        return True

    async def send_test_email(self, recipient: str | None = None) -> bool:
        target_to = (recipient or self.sender_email).strip()
        if not self.is_configured() or not target_to:
            return False

        subject = "[FlightHunter] Kiểm tra kết nối Gmail SMTP thành công"
        plain_text = "Hệ thống Flight Hunter đã kết nối Gmail SMTP thành công."
        html_body = "<p>Hệ thống <b>Flight Hunter</b> đã kết nối <b>Gmail SMTP</b> thành công.</p>"
        await asyncio.to_thread(self._send_smtp_sync, target_to, subject, html_body, plain_text)
        return True
