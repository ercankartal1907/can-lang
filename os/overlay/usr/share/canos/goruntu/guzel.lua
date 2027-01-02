-- Güzelleştirerek oynat: kare kaçarsa bir kademe hafifler, Ctrl+G ile karşılaştırılır.
local o = { ust = "", orta = "" }
require("mp.options").read_options(o, "guzel")
local kademe = {}
for _, y in ipairs({ o.ust, o.orta }) do if y ~= "" then kademe[#kademe + 1] = y end end
local n, acik, once, kotu = 1, true, 0, 0
local function uygula()
  -- ArtCNN eski "gpu" cizicisinde mpv 0.37yi cokertir: yalniz gpu-next
  local y = acik and mp.get_property("current-vo") == "gpu-next" and kademe[n]
  mp.set_property_native("glsl-shaders", y and { y } or {})
  mp.set_property("deband", acik and "yes" or "no")
end
mp.add_forced_key_binding("ctrl+g", "guzel", function()
  acik = not acik; uygula(); mp.osd_message(acik and "Güzelleştirme açık" or "Güzelleştirme kapalı (özgün görüntü)", 2)
end)
mp.register_event("file-loaded", function() once, kotu = 0, 0; uygula(); mp.osd_message("Güzelleştirme açık. Karşılaştırmak için Ctrl+G", 4) end)
mp.add_periodic_timer(2, function()
  if not acik or not kademe[n] or mp.get_property_native("pause") then return end
  local s = (mp.get_property_number("frame-drop-count") or 0)
  kotu = s - once > 4 and kotu + 1 or 0; once = s
  if kotu >= 2 then n, kotu = n + 1, 0; uygula(); mp.osd_message("Görüntü takılmasın diye bir kademe hafifletildi", 3) end
end)
