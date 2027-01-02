# isaretleme

```can
içe_aktar "std/isaretleme.can"
yazdır(isaretleme_satir(""))
yazdır(isaretleme_html(""))
```
```text


```

```can
içe_aktar "std/isaretleme.can"
yazdır(isaretleme_satir("İğde & <su>"))
yazdır(isaretleme_html("İğde & <su>"))
```
```text
İğde &amp; &lt;su&gt;
<p>İğde &amp; &lt;su&gt;</p>
```

```can
içe_aktar "std/isaretleme.can"
yazdır(isaretleme_satir("*a* **b** `<x>`"))
yazdır(isaretleme_html("*a* **b** `<x>`"))
```
```text
<em>a</em> <strong>b</strong> <code>&lt;x&gt;</code>
<p><em>a</em> <strong>b</strong> <code>&lt;x&gt;</code></p>
```

```can
içe_aktar "std/isaretleme.can"
yazdır(isaretleme_satir("[ç](https://a.tr/?x=1&y=2)"))
yazdır(isaretleme_html("[ç](https://a.tr/?x=1&y=2)"))
```
```text
<a href="https://a.tr/?x=1&amp;y=2">ç</a>
<p><a href="https://a.tr/?x=1&amp;y=2">ç</a></p>
```

```can
içe_aktar "std/isaretleme.can"
yazdır(isaretleme_satir("[x](javascript:alert)"))
yazdır(isaretleme_html("[x](javascript:alert)"))
```
```text
[x](javascript:alert)
<p>[x](javascript:alert)</p>
```

```can
içe_aktar "std/isaretleme.can"
yazdır(isaretleme_html("## Çay\n- süt\n- şeker"))
```
```text
<h2>Çay</h2><ul><li>süt</li><li>şeker</li></ul>
```
