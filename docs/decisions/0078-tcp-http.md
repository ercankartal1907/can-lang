# 0078 — TCP istemcisi ve http komutu

Status: accepted (1.9.0)

`kernel/ag.can` içine tek bağlantılı bir TCP istemcisi eklendi: el sıkışma (SYN, SYN-ACK, ACK), veri gönderme, gelen veriyi sıra numarasıyla kabul edip ACK'leme, FIN ile kapanış; sağlama toplamı sahte başlıkla hesaplanır. Yeniden gönderme ve pencere yönetimi yok (kayıp paket zaman aşımına düşer), yanıt en çok 64 KB. Kabukta `http AD [YOL]`: ad DNS ile çözülür, `GET YOL HTTP/1.0` gönderilir, yanıt başlıklarıyla yazdırılır; yalnız port 80 (HTTPS yok). Alt ağ dışı adresler ağ geçidi MAC'i üzerinden gider. Sahte v86 eşi 80. portta küçük bir sayfa sunar.

**Verified** in v86 only.
