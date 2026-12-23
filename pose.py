"""Lettura e misura delle pose N.I.N.A. del Seestar (usato da live_mac.py e prepara_notte.py)."""
import numpy as np, cv2
def leggi(p):
    b = open(p, "rb").read(); i = 0; h = {}
    while not b[i:i+8].startswith(b"END "): h[b[i:i+8].decode().strip()] = b[i+10:i+80].decode("latin1").split("/")[0].strip(" '"); i += 80
    i = (i // 2880 + 1) * 2880; a = np.frombuffer(b, ">i2", 1080 * 1920, i).reshape(1920, 1080).astype(np.float32) + 32768
    return np.dstack([a[::2, 1::2], (a[::2, ::2] + a[1::2, 1::2]) / 2, a[1::2, ::2]]), h, float(np.median(a))   # R G B
def pulisci(c):
    for k in range(3):
        m = cv2.medianBlur(c[..., k], 3); d = c[..., k] - m; s = 1.48 * np.median(np.abs(d)); c[..., k] = np.where(np.abs(d) > 12 * s, np.where(m > np.median(m) + 6 * s, c[..., k], m), c[..., k])
    return c
def stelle(g):
    f = cv2.GaussianBlur(g, (0, 0), .6) - np.median(g); s = 1.48 * np.median(np.abs(f)); n, l, st, _ = cv2.connectedComponentsWithStats((f > 8 * s).astype(np.uint8)); r = []
    for j in range(1, n):
        x, y, w, h, ar = st[j]
        if not 6 <= ar <= 400: continue
        q = np.where(l[y:y+h, x:x+w] == j, f[y:y+h, x:x+w], 0); t = q.sum(); Y, X = np.indices(q.shape); cy, cx = (q*Y).sum()/t, (q*X).sum()/t; xy = (q*(X-cx)*(Y-cy)).sum()/t
        v = np.linalg.eigvalsh([[(q*(X-cx)**2).sum()/t, xy], [xy, (q*(Y-cy)**2).sum()/t]]); r.append((np.sqrt(v[1]/max(v[0], .05)), 2*(q*np.hypot(X-cx, Y-cy)).sum()/t))
    return (len(r), *np.median(np.array(r), 0)) if r else (0, 9, 9)
def posizioni(g, n=45):
    """Centri delle n stelle più luminose (x, y), dalla più luminosa."""
    f = cv2.GaussianBlur(g, (0, 0), 1.2) - cv2.GaussianBlur(g, (0, 0), 15); s = 1.48 * np.median(np.abs(f - np.median(f))); _, l, st, _ = cv2.connectedComponentsWithStats((f > 6 * s).astype(np.uint8)); r = []
    for x, y, w, h, ar in st[1:]:
        if 4 <= ar <= 600 and x > 3 and y > 3 and x + w < g.shape[1] - 3 and y + h < g.shape[0] - 3:
            q = np.clip(f[y:y+h, x:x+w], 0, None); Y, X = np.indices(q.shape); t = q.sum(); r.append((t, x + (q * X).sum() / t, y + (q * Y).sum() / t))
    return np.array(sorted(r, reverse=True)[:n], np.float32).reshape(-1, 3)[:, 1:]
def allinea(A, B, tol=2.0, minime=8):
    """Matrice 2x3 che porta i punti del riferimento A sulla posa B (rotazione e spostamento qualsiasi, scala fissa), o None.
    Ogni coppia di stelle di A cerca in B coppie alla stessa distanza; vince la trasformazione con più stelle in comune."""
    if len(A) < minime or len(B) < minime: return None, 0
    a = A[:, 0] + 1j * A[:, 1]; b = B[:, 0] + 1j * B[:, 1]; dB = np.abs(b[:, None] - b[None]); migliore = 0; T = None
    coppie = sorted(((i, j) for i in range(min(25, len(a))) for j in range(i)), key=sum)
    for i, j in coppie:
        d = abs(a[i] - a[j])
        if d < 60: continue
        k, m = np.where(np.abs(dB - d) < tol)
        if not len(k): continue
        r = (b[k] - b[m]) / (a[i] - a[j]); r /= np.abs(r); t = (b[k] + b[m]) / 2 - r * (a[i] + a[j]) / 2
        p = r[:, None] * a[None] + t[:, None]; v = (np.abs(p[..., None] - b).min(-1) < tol).sum(1); q = int(v.argmax())
        if v[q] > migliore: migliore = int(v[q]); T = (r[q], t[q])
        if migliore >= max(minime, .6 * min(len(a), len(b))): break
    if migliore < minime: return None, migliore
    for _ in range(3):   # affina ai minimi quadrati sulle stelle in comune
        e = np.abs((T[0] * a + T[1])[:, None] - b); k = e.argmin(1); ok = e.min(1) < tol; x, y = a[ok], b[k[ok]]; r = ((y - y.mean()) * np.conj(x - x.mean())).sum(); r /= abs(r); T = (r, y.mean() - r * x.mean())
    r, t = T; return np.float32([[r.real, -r.imag, t.real], [r.imag, r.real, t.imag]]), int(ok.sum())
