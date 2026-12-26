# 0076 — UDP, DNS ve DHCP

Status: accepted (1.7.0)

UDP/IPv4 çerçeveleri (`udp_yolla`), DNS A sorgusu (`dns_coz`, UDP 53, ad sıkıştırma işaretçisi çözülür) ve DHCP discover/offer/request/ack (`dhcp_al`) `kernel/ag.can` içine eklendi. Kabukta `dhcp`, `dns AD`; `ping` artık ad da alır; `ag` DNS adresini de gösterir. Varsayılan DNS 10.0.2.3 (QEMU). TCP yok. Sahte v86 eşi DNS (hep 93.184.216.34) ve DHCP (10.0.2.77) yanıtlar.

**Verified** in v86 only.
