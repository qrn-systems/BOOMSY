/*
 * boomsymusic : plugin NSIS du setup Boomsy.
 *
 *   boomsymusic::Lang <langid par défaut>          -> pile : 1036 (français), 1033 (anglais) ou "cancel"
 *       Fenêtre sombre de choix de la langue, aux couleurs de l'app.
 *   boomsymusic::Play "<fichier.wav>" "<crédit>" <volume 0-100>
 *       Musique en boucle (fondu croisé fin -> début), bouton couper le son, curseur de volume
 *       et crédit dans la barre du bas.
 *   boomsymusic::SkinPage <hwnd de la page>
 *       Cadres (« Dossier d'installation », « Description ») redessinés en sombre.
 *   boomsymusic::Stop
 *
 * WAV PCM 16 bits uniquement. Compilation : build.sh (i686-w64-mingw32-gcc, NSIS x86-unicode).
 */
#define UNICODE
#define _UNICODE
#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <windowsx.h>
#include <mmsystem.h>
#include <uxtheme.h>

/* ---- interface plugin NSIS (Unicode) ---- */
typedef struct _stack_t { struct _stack_t *next; WCHAR text[1]; } stack_t;
typedef UINT_PTR (*NSISPLUGINCALLBACK)(int);
enum { NSPIM_UNLOAD = 0, NSPIM_GUIUNLOAD = 1 };
typedef struct {
  void *exec_flags;
  int (__stdcall *ExecuteCodeSegment)(int, HWND);
  void (__stdcall *validate_filename)(LPWSTR);
  int (__stdcall *RegisterPluginCallback)(HMODULE, NSISPLUGINCALLBACK);
} extra_parameters;

static HMODULE g_mod;
static int g_strsize;
static stack_t **g_stack;

static void popstr(WCHAR *out, int n) {
  out[0] = 0;
  if (!g_stack || !*g_stack) return;
  stack_t *th = *g_stack;
  lstrcpynW(out, th->text, n);
  *g_stack = th->next;
  GlobalFree((HGLOBAL)th);
}

static void pushstr(const WCHAR *s) {
  if (!g_stack) return;
  stack_t *th = (stack_t *)GlobalAlloc(GPTR, sizeof(stack_t) + g_strsize * sizeof(WCHAR));
  if (!th) return;
  lstrcpynW(th->text, s, g_strsize);
  th->next = *g_stack;
  *g_stack = th;
}

/* ---- couleurs (celles de l'app) ---- */
#define C_BG     RGB(0x11, 0x13, 0x18)
#define C_FIELD  RGB(0x18, 0x1B, 0x21)
#define C_HOVER  RGB(0x22, 0x25, 0x2D)
#define C_BORDER RGB(0x30, 0x34, 0x3E)
#define C_TRACK  RGB(0x3A, 0x3E, 0x48)
#define C_FG     RGB(0xF2, 0xF4, 0xF8)
#define C_MUTED  RGB(0x8A, 0x90, 0x9C)
#define C_ACC    RGB(0xA3, 0xD6, 0x3A)   /* vert Boomsy */
#define C_THUMB  RGB(0xD8, 0xDC, 0xE4)

#define ID_MUTE 0x5A01
#define ID_VOL  0x5A02
#define ID_TXT  0x5A03

static UINT_PTR plugin_cb(int msg);
static void keep_loaded(extra_parameters *extra) {
  static int done;
  if (!done && extra && extra->RegisterPluginCallback) { extra->RegisterPluginCallback(g_mod, plugin_cb); done = 1; }
}

/* ---- petites aides de dessin ---- */
static void fill_round(HDC dc, int x, int y, int w, int h, int r, COLORREF fill, COLORREF line) {
  HBRUSH b = CreateSolidBrush(fill);
  HPEN p = CreatePen(PS_SOLID, 1, line);
  HGDIOBJ ob = SelectObject(dc, b), op = SelectObject(dc, p);
  RoundRect(dc, x, y, x + w, y + h, r, r);
  SelectObject(dc, ob); SelectObject(dc, op);
  DeleteObject(b); DeleteObject(p);
}

/* Dessine en 4x dans une image puis réduit : bords lisses (pas d'escalier). */
typedef void (*paint_fn)(HDC dc, int w, int h, int k, void *ctx);
static void paint_smooth(HDC dst, int x, int y, int w, int h, paint_fn fn, void *ctx) {
  const int k = 4;
  HDC m = CreateCompatibleDC(dst);
  HBITMAP bm = CreateCompatibleBitmap(dst, w * k, h * k);
  HGDIOBJ ob = SelectObject(m, bm);
  fn(m, w * k, h * k, k, ctx);
  SetStretchBltMode(dst, HALFTONE);
  SetBrushOrgEx(dst, 0, 0, NULL);
  StretchBlt(dst, x, y, w, h, m, 0, 0, w * k, h * k, SRCCOPY);
  SelectObject(m, ob); DeleteObject(bm); DeleteDC(m);
}

static HFONT make_font(int px, int weight, const WCHAR *face) {
  return CreateFontW(-px, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                     CLEARTYPE_QUALITY, DEFAULT_PITCH, face);
}

static void dark_titlebar(HWND h) {
  BOOL on = TRUE;
  typedef HRESULT (WINAPI *DwmSet)(HWND, DWORD, LPCVOID, DWORD);
  HMODULE dwm = LoadLibraryW(L"dwmapi.dll");
  if (!dwm) return;
  DwmSet f = (DwmSet)GetProcAddress(dwm, "DwmSetWindowAttribute");
  if (f && f(h, 20, &on, sizeof on) != S_OK) f(h, 19, &on, sizeof on);
}

/* ======================================================================
 *  Audio
 * ====================================================================== */
static short *g_pcm;
static DWORD g_frames, g_pos;
static WAVEFORMATEX g_fmt;
static HWAVEOUT g_wo;
static HANDLE g_thread, g_evt;
static volatile LONG g_run;
static volatile LONG g_target = 80; /* 0-100 */
static volatile LONG g_muted;
static float g_gain;
static DWORD g_xf;      /* fondu croisé de boucle, en trames */
static float *g_xfcos;
#define NBUF 4
#define BUF_FRAMES 4410

static int load_wav(const WCHAR *path) {
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
  if (f == INVALID_HANDLE_VALUE) return 0;
  DWORD size = GetFileSize(f, NULL), got = 0;
  BYTE *buf = (BYTE *)HeapAlloc(GetProcessHeap(), 0, size);
  if (!buf) { CloseHandle(f); return 0; }
  ReadFile(f, buf, size, &got, NULL);
  CloseHandle(f);
  if (got < 44 || memcmp(buf, "RIFF", 4) || memcmp(buf + 8, "WAVE", 4)) { HeapFree(GetProcessHeap(), 0, buf); return 0; }
  DWORD p = 12; int have_fmt = 0;
  while (p + 8 <= got) {
    DWORD len = *(DWORD *)(buf + p + 4);
    if (!memcmp(buf + p, "fmt ", 4) && len >= 16) {
      memcpy(&g_fmt, buf + p + 8, 16);
      g_fmt.cbSize = 0; have_fmt = 1;
    } else if (!memcmp(buf + p, "data", 4) && have_fmt) {
      if (g_fmt.wFormatTag != WAVE_FORMAT_PCM || g_fmt.wBitsPerSample != 16) break;
      if (len > got - p - 8) len = got - p - 8;
      g_pcm = (short *)HeapAlloc(GetProcessHeap(), 0, len);
      if (!g_pcm) break;
      memcpy(g_pcm, buf + p + 8, len);
      g_frames = len / g_fmt.nBlockAlign;
      HeapFree(GetProcessHeap(), 0, buf);
      /* fondu croisé de 300 ms entre la fin et le début : la boucle ne coupe jamais */
      g_xf = g_fmt.nSamplesPerSec * 3 / 10;
      if (g_frames < g_xf * 4) g_xf = 0;
      if (g_xf) {
        g_xfcos = (float *)HeapAlloc(GetProcessHeap(), 0, g_xf * sizeof(float));
        if (!g_xfcos) g_xf = 0;
        else for (DWORD k = 0; k < g_xf; k++) {
          double x = (double)k / g_xf * 1.5707963267948966, x2 = x * x;
          g_xfcos[k] = (float)(1 - x2 / 2 + x2 * x2 / 24 - x2 * x2 * x2 / 720 + x2 * x2 * x2 * x2 / 40320);
        }
      }
      return g_frames > 0;
    }
    p += 8 + len + (len & 1);
  }
  HeapFree(GetProcessHeap(), 0, buf);
  return 0;
}

static void fill(short *out, DWORD frames) {
  int ch = g_fmt.nChannels;
  float target = g_muted ? 0.f : g_target / 100.f;
  target = target * target; /* courbe plus naturelle pour l'oreille */
  float step = 1.f / (g_fmt.nSamplesPerSec * 0.15f);
  for (DWORD i = 0; i < frames; i++) {
    if (g_gain < target) { g_gain += step; if (g_gain > target) g_gain = target; }
    else if (g_gain > target) { g_gain -= step; if (g_gain < target) g_gain = target; }
    const short *src = g_pcm + (size_t)g_pos * ch;
    if (g_xf && g_pos >= g_frames - g_xf) {
      DWORD k = g_pos - (g_frames - g_xf);
      float fo = g_xfcos[k], fi = g_xfcos[g_xf - 1 - k];
      const short *head = g_pcm + (size_t)k * ch;
      for (int c = 0; c < ch; c++) {
        float v = (src[c] * fo + head[c] * fi) * g_gain;
        if (v > 32767.f) v = 32767.f; else if (v < -32768.f) v = -32768.f;
        out[i * ch + c] = (short)v;
      }
    } else {
      for (int c = 0; c < ch; c++) out[i * ch + c] = (short)(src[c] * g_gain);
    }
    if (++g_pos >= g_frames) g_pos = g_xf;
  }
}

static DWORD WINAPI audio_thread(LPVOID unused) {
  (void)unused;
  WAVEHDR hdr[NBUF];
  short *mem = (short *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, (size_t)NBUF * BUF_FRAMES * g_fmt.nBlockAlign);
  if (!mem) return 0;
  for (int i = 0; i < NBUF; i++) {
    ZeroMemory(&hdr[i], sizeof hdr[i]);
    hdr[i].lpData = (LPSTR)(mem + (size_t)i * BUF_FRAMES * g_fmt.nChannels);
    hdr[i].dwBufferLength = BUF_FRAMES * g_fmt.nBlockAlign;
    fill((short *)hdr[i].lpData, BUF_FRAMES);
    waveOutPrepareHeader(g_wo, &hdr[i], sizeof hdr[i]);
    waveOutWrite(g_wo, &hdr[i], sizeof hdr[i]);
  }
  while (g_run) {
    WaitForSingleObject(g_evt, 200);
    for (int i = 0; i < NBUF && g_run; i++) {
      if (hdr[i].dwFlags & WHDR_DONE) {
        fill((short *)hdr[i].lpData, BUF_FRAMES);
        waveOutWrite(g_wo, &hdr[i], sizeof hdr[i]);
      }
    }
  }
  waveOutReset(g_wo);
  for (int i = 0; i < NBUF; i++) waveOutUnprepareHeader(g_wo, &hdr[i], sizeof hdr[i]);
  HeapFree(GetProcessHeap(), 0, mem);
  return 0;
}

static void stop_audio(void) {
  if (g_thread) {
    InterlockedExchange(&g_muted, 1);
    Sleep(180); /* petit fondu de sortie */
    InterlockedExchange(&g_run, 0);
    SetEvent(g_evt);
    WaitForSingleObject(g_thread, 2000);
    CloseHandle(g_thread); g_thread = NULL;
  }
  if (g_wo) { waveOutClose(g_wo); g_wo = NULL; }
  if (g_evt) { CloseHandle(g_evt); g_evt = NULL; }
  if (g_pcm) { HeapFree(GetProcessHeap(), 0, g_pcm); g_pcm = NULL; }
  if (g_xfcos) { HeapFree(GetProcessHeap(), 0, g_xfcos); g_xfcos = NULL; }
  g_xf = 0;
}

/* ======================================================================
 *  Barre du bas : bouton son, curseur de volume, crédit
 * ====================================================================== */
static HWND g_parent, g_btn, g_vol, g_txt;
static WNDPROC g_oldproc;
static HBRUSH g_bgbrush;
static HFONT g_icofont;
static int g_btn_hover, g_vol_hover, g_vol_drag;
static float g_s = 1.f;

static WCHAR volume_glyph(void) {
  if (g_muted || g_target == 0) return 0xE74F;  /* muet */
  if (g_target < 34) return 0xE993;
  if (g_target < 67) return 0xE994;
  return 0xE995;
}

static void draw_button(const DRAWITEMSTRUCT *d) {
  HDC dc = d->hDC; RECT r = d->rcItem;
  HBRUSH bg = CreateSolidBrush(C_BG);
  FillRect(dc, &r, bg); DeleteObject(bg);
  if (g_btn_hover) fill_round(dc, r.left, r.top, r.right - r.left, r.bottom - r.top, (int)(8 * g_s), C_HOVER, C_HOVER);
  SetBkMode(dc, TRANSPARENT);
  SetTextColor(dc, g_muted ? C_MUTED : C_FG);
  HFONT old = (HFONT)SelectObject(dc, g_icofont);
  WCHAR glyph[2] = { volume_glyph(), 0 };
  DrawTextW(dc, glyph, 1, &r, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
  SelectObject(dc, old);
}

typedef struct { int value; int hover; int muted; } vol_ctx;
static void paint_vol(HDC dc, int w, int h, int k, void *p) {
  vol_ctx *c = (vol_ctx *)p;
  RECT all = { 0, 0, w, h };
  HBRUSH bg = CreateSolidBrush(C_BG); FillRect(dc, &all, bg); DeleteObject(bg);
  int th = (int)(4 * g_s * k), tr = th;
  int thumb_w = (int)(12 * g_s * k), thumb_h = (int)(12 * g_s * k);
  int x0 = thumb_w / 2, x1 = w - thumb_w / 2, y = h / 2;
  int xv = x0 + (x1 - x0) * c->value / 100;
  fill_round(dc, x0, y - th / 2, x1 - x0, th, tr, C_TRACK, C_TRACK);
  if (xv > x0) fill_round(dc, x0, y - th / 2, xv - x0, th, tr, c->muted ? C_MUTED : C_ACC, c->muted ? C_MUTED : C_ACC);
  /* curseur rond */
  HBRUSH b = CreateSolidBrush(c->hover ? RGB(255, 255, 255) : C_THUMB);
  HPEN pn = CreatePen(PS_SOLID, 1, c->hover ? RGB(255, 255, 255) : C_THUMB);
  HGDIOBJ ob = SelectObject(dc, b), op = SelectObject(dc, pn);
  Ellipse(dc, xv - thumb_w / 2, y - thumb_h / 2, xv + thumb_w / 2, y + thumb_h / 2);
  SelectObject(dc, ob); SelectObject(dc, op); DeleteObject(b); DeleteObject(pn);
}

static void set_volume(int v, int from_user) {
  if (v < 0) v = 0;
  if (v > 100) v = 100;
  InterlockedExchange(&g_target, v);
  if (from_user && g_muted && v > 0) InterlockedExchange(&g_muted, 0);
  if (g_vol) InvalidateRect(g_vol, NULL, FALSE);
  if (g_btn) InvalidateRect(g_btn, NULL, FALSE);
}

static int vol_from_x(HWND h, int x) {
  RECT r; GetClientRect(h, &r);
  int tw = (int)(12 * g_s), x0 = tw / 2, x1 = r.right - tw / 2;
  if (x1 <= x0) return g_target;
  return (x - x0) * 100 / (x1 - x0);
}

static LRESULT CALLBACK vol_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  switch (m) {
  case WM_PAINT: {
    PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
    RECT r; GetClientRect(h, &r);
    vol_ctx c = { g_target, g_vol_hover || g_vol_drag, g_muted };
    paint_smooth(dc, 0, 0, r.right, r.bottom, paint_vol, &c);
    EndPaint(h, &ps);
    return 0;
  }
  case WM_ERASEBKGND: return 1;
  case WM_LBUTTONDOWN:
    SetCapture(h); g_vol_drag = 1;
    set_volume(vol_from_x(h, GET_X_LPARAM(l)), 1);
    return 0;
  case WM_MOUSEMOVE:
    if (!g_vol_hover) {
      TRACKMOUSEEVENT t = { sizeof t, TME_LEAVE, h, 0 };
      TrackMouseEvent(&t); g_vol_hover = 1; InvalidateRect(h, NULL, FALSE);
    }
    if (g_vol_drag) set_volume(vol_from_x(h, GET_X_LPARAM(l)), 1);
    return 0;
  case WM_MOUSELEAVE: g_vol_hover = 0; InvalidateRect(h, NULL, FALSE); return 0;
  case WM_LBUTTONUP: if (g_vol_drag) { g_vol_drag = 0; ReleaseCapture(); InvalidateRect(h, NULL, FALSE); } return 0;
  case WM_MOUSEWHEEL: set_volume(g_target + (GET_WHEEL_DELTA_WPARAM(w) > 0 ? 5 : -5), 1); return 0;
  case WM_SETCURSOR: SetCursor(LoadCursor(NULL, IDC_HAND)); return TRUE;
  }
  return DefWindowProcW(h, m, w, l);
}

static void remove_ui(void) {
  if (g_parent && g_oldproc && IsWindow(g_parent))
    SetWindowLongPtrW(g_parent, GWLP_WNDPROC, (LONG_PTR)g_oldproc);
  g_oldproc = NULL;
  if (g_btn && IsWindow(g_btn)) DestroyWindow(g_btn);
  if (g_vol && IsWindow(g_vol)) DestroyWindow(g_vol);
  if (g_txt && IsWindow(g_txt)) DestroyWindow(g_txt);
  g_btn = g_vol = g_txt = NULL;
  if (g_icofont) { DeleteObject(g_icofont); g_icofont = NULL; }
  if (g_bgbrush) { DeleteObject(g_bgbrush); g_bgbrush = NULL; }
}

static void toggle_mute(void) {
  InterlockedExchange(&g_muted, !g_muted);
  InvalidateRect(g_btn, NULL, FALSE);
  if (g_vol) InvalidateRect(g_vol, NULL, FALSE);
}

static LRESULT CALLBACK parent_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  switch (m) {
  case WM_DRAWITEM:
    if (w == ID_MUTE) { draw_button((const DRAWITEMSTRUCT *)l); return TRUE; }
    break;
  case WM_COMMAND:
    if (LOWORD(w) == ID_MUTE) {
      toggle_mute();
      HWND next = GetDlgItem(h, 1);
      if (next && IsWindowEnabled(next)) PostMessageW(h, WM_NEXTDLGCTL, (WPARAM)next, TRUE);
      return 0;
    }
    break;
  case WM_CTLCOLORSTATIC:
    if ((HWND)l == g_txt) {
      SetTextColor((HDC)w, C_MUTED);
      SetBkColor((HDC)w, C_BG);
      return (LRESULT)g_bgbrush;
    }
    break;
  case WM_SETCURSOR:
    if ((HWND)w == g_btn) {
      SetCursor(LoadCursor(NULL, IDC_HAND));
      if (!g_btn_hover) { g_btn_hover = 1; InvalidateRect(g_btn, NULL, FALSE); }
      return TRUE;
    } else if (g_btn_hover) { g_btn_hover = 0; InvalidateRect(g_btn, NULL, FALSE); }
    break;
  case WM_DESTROY: {
    stop_audio();
    WNDPROC p = g_oldproc; remove_ui();
    return CallWindowProcW(p, h, m, w, l);
  }
  }
  return CallWindowProcW(g_oldproc, h, m, w, l);
}

typedef struct { int top_min, top_max; HWND found; } line_find;
static BOOL CALLBACK find_line(HWND c, LPARAM p) {
  line_find *f = (line_find *)p;
  WCHAR cls[16]; GetClassNameW(c, cls, 16);
  if (lstrcmpiW(cls, L"Static")) return TRUE;
  LONG st = GetWindowLongW(c, GWL_STYLE) & SS_TYPEMASK;
  if (st != SS_ETCHEDHORZ && st != SS_ETCHEDFRAME && st != SS_BLACKRECT && st != SS_GRAYRECT) return TRUE;
  RECT r; GetWindowRect(c, &r); MapWindowPoints(NULL, GetParent(c), (POINT *)&r, 2);
  if (r.top >= f->top_min && r.top <= f->top_max) { f->found = c; return FALSE; }
  return TRUE;
}

/* cache les lignes gravées du bas posées directement sur la fenêtre (pas celles des pages) */
static BOOL CALLBACK hide_line(HWND c, LPARAM p) {
  if (GetParent(c) != (HWND)p) return TRUE;
  WCHAR cls[16]; GetClassNameW(c, cls, 16);
  if (lstrcmpiW(cls, L"Static")) return TRUE;
  LONG st = GetWindowLongW(c, GWL_STYLE) & SS_TYPEMASK;
  if (st != SS_ETCHEDHORZ && st != SS_ETCHEDFRAME) return TRUE;
  /* seulement la moitié basse : le trait sous l'en-tête reste */
  RECT r, pc; GetWindowRect(c, &r); MapWindowPoints(NULL, (HWND)p, (POINT *)&r, 2);
  GetClientRect((HWND)p, &pc);
  if (r.top > pc.bottom / 2) ShowWindow(c, SW_HIDE);
  return TRUE;
}

static void create_ui(HWND parent, const WCHAR *credit) {
  g_parent = parent;
  g_bgbrush = CreateSolidBrush(C_BG);
  WNDCLASSW wc = { 0 };
  wc.lpfnWndProc = vol_proc; wc.hInstance = g_mod; wc.lpszClassName = L"BoomsyVolume";
  wc.hCursor = LoadCursor(NULL, IDC_HAND);
  RegisterClassW(&wc);

  RECT rb; HWND back = GetDlgItem(parent, 3);
  if (!back) back = GetDlgItem(parent, 1);
  GetWindowRect(back, &rb);
  MapWindowPoints(NULL, parent, (POINT *)&rb, 2);
  int bh = rb.bottom - rb.top;            /* ≈ 23 px à 100 % */
  g_s = bh / 23.f;
  float s = g_s;
  int x = (int)(10 * s), y = rb.top;
  HFONT dlgfont = (HFONT)SendMessageW(back, WM_GETFONT, 0, 0);
  g_icofont = make_font((int)(16 * s), FW_NORMAL, L"Segoe MDL2 Assets");

  g_btn = CreateWindowExW(0, L"BUTTON", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_CLIPSIBLINGS | BS_OWNERDRAW,
                          x, y, bh + (int)(6 * s), bh, parent, (HMENU)(INT_PTR)ID_MUTE, NULL, NULL);
  x += bh + (int)(12 * s);
  g_vol = CreateWindowExW(0, L"BoomsyVolume", L"", WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS,
                          x, y, (int)(96 * s), bh, parent, (HMENU)(INT_PTR)ID_VOL, g_mod, NULL);

  /* ligne du bas : on cache le double du texte « QRN Systems » (il le rendait flou) */

  /* crédit : à droite sur la ligne du bas, au-dessus du bouton Annuler */
  RECT rbr, rc; HWND brand = GetDlgItem(parent, 1028), cancel = GetDlgItem(parent, 2);
  if (brand && cancel && credit[0]) {
    GetWindowRect(brand, &rbr); MapWindowPoints(NULL, parent, (POINT *)&rbr, 2);
    GetWindowRect(cancel, &rc); MapWindowPoints(NULL, parent, (POINT *)&rc, 2);
    HDC dc = GetDC(parent);
    HFONT old = (HFONT)SelectObject(dc, dlgfont ? (HGDIOBJ)dlgfont : GetStockObject(DEFAULT_GUI_FONT));
    SIZE ts = { 0, 0 };
    GetTextExtentPoint32W(dc, credit, lstrlenW(credit), &ts);
    SelectObject(dc, old); ReleaseDC(parent, dc);
    int pad = (int)(8 * s);
    int tw = ts.cx + pad;
    int tx = rc.right - tw;
    int th = ts.cy + 2;
    int cy = (rbr.top + rbr.bottom) / 2;
    /* la ligne s'arrête avant le crédit */
    line_find lf = { cy - (int)(12 * s), cy + (int)(12 * s), NULL };
    EnumChildWindows(parent, find_line, (LPARAM)&lf);
    if (lf.found) {
      RECT rl; GetWindowRect(lf.found, &rl); MapWindowPoints(NULL, parent, (POINT *)&rl, 2);
      int nw = tx - rl.left;
      if (nw > 0) SetWindowPos(lf.found, NULL, 0, 0, nw, rl.bottom - rl.top, SWP_NOMOVE | SWP_NOZORDER);
      cy = (rl.top + rl.bottom) / 2;
    }
    g_txt = CreateWindowExW(0, L"STATIC", credit, WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS | SS_RIGHT | SS_NOPREFIX,
                            tx, cy - th / 2, tw, th, parent, (HMENU)(INT_PTR)ID_TXT, NULL, NULL);
    if (dlgfont) SendMessageW(g_txt, WM_SETFONT, (WPARAM)dlgfont, TRUE);
    SetWindowPos(g_txt, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE);
  }

  g_oldproc = (WNDPROC)SetWindowLongPtrW(parent, GWLP_WNDPROC, (LONG_PTR)parent_proc);
}

/* ======================================================================
 *  Cadres des pages (groupbox) redessinés en sombre
 * ====================================================================== */
static LRESULT CALLBACK group_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  WNDPROC oldp = (WNDPROC)GetPropW(h, L"BoomsyOldProc");
  if (m == WM_PAINT) {
    PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
    RECT r; GetClientRect(h, &r);
    HFONT f = (HFONT)SendMessageW(h, WM_GETFONT, 0, 0);
    HFONT old = (HFONT)SelectObject(dc, f ? (HGDIOBJ)f : GetStockObject(DEFAULT_GUI_FONT));
    WCHAR txt[128]; int n = GetWindowTextW(h, txt, 128);
    SIZE ts = { 0, 0 }; GetTextExtentPoint32W(dc, txt, n, &ts);
    int top = ts.cy / 2;
    /* cadre fin aux couleurs de l'app (pas de fond : celui de la page reste) */
    HPEN pn = CreatePen(PS_SOLID, 1, C_BORDER);
    HGDIOBJ op = SelectObject(dc, pn), ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
    int rr = MulDiv(8, ts.cy, 16);
    RoundRect(dc, r.left, r.top + top, r.right, r.bottom, rr, rr);
    SelectObject(dc, op); SelectObject(dc, ob); DeleteObject(pn);
    if (n) {
      RECT tr = { r.left + 8, r.top, r.left + 8 + ts.cx + 8, r.top + ts.cy };
      HBRUSH bg = CreateSolidBrush(C_BG); FillRect(dc, &tr, bg); DeleteObject(bg);
      SetBkMode(dc, TRANSPARENT); SetTextColor(dc, C_MUTED);
      TextOutW(dc, tr.left + 4, tr.top, txt, n);
    }
    SelectObject(dc, old);
    EndPaint(h, &ps);
    return 0;
  }
  if (m == WM_NCDESTROY) {
    SetWindowLongPtrW(h, GWLP_WNDPROC, (LONG_PTR)oldp);
    RemovePropW(h, L"BoomsyOldProc");
  }
  return CallWindowProcW(oldp, h, m, w, l);
}

static void skin_button(HWND c);
static void skin_check(HWND c);
static BOOL CALLBACK skin_child(HWND c, LPARAM p) {
  (void)p;
  WCHAR cls[16]; GetClassNameW(c, cls, 16);
  if (!lstrcmpiW(cls, L"Button")) { skin_button(c); skin_check(c); }
  if (!lstrcmpiW(cls, L"Button") && (GetWindowLongW(c, GWL_STYLE) & BS_TYPEMASK) == BS_GROUPBOX) {
    if (!GetPropW(c, L"BoomsyOldProc")) {
      WNDPROC old = (WNDPROC)SetWindowLongPtrW(c, GWLP_WNDPROC, (LONG_PTR)group_proc);
      SetPropW(c, L"BoomsyOldProc", (HANDLE)old);
    }
    InvalidateRect(c, NULL, TRUE);
  }
  return TRUE;
}

/* ======================================================================
 *  Boutons (Précédent, Suivant, Annuler, Parcourir…) au style de l'app
 * ====================================================================== */
#define BTN_PROP L"BoomsyBtnProc"
#define BTN_HOVER L"BoomsyBtnHover"

typedef struct { int hover, pressed, def, enabled, focus; float s; } btn_ctx;
static void paint_btn_shape(HDC dc, int w, int h, int k, void *p) {
  btn_ctx *c = (btn_ctx *)p;
  RECT all = { 0, 0, w, h };
  HBRUSH bg = CreateSolidBrush(C_BG); FillRect(dc, &all, bg); DeleteObject(bg);
  int rad = (int)(12 * c->s * k);
  int bw = (int)((c->def && c->enabled ? 2 : 1) * c->s * k); if (bw < k) bw = k;
  COLORREF border, fillc;
  if (!c->enabled) { border = RGB(0x23, 0x26, 0x2E); fillc = RGB(0x15, 0x17, 0x1C); }
  else {
    border = c->def ? C_ACC : (c->hover ? RGB(0x45, 0x4A, 0x56) : C_BORDER);
    fillc = c->pressed ? RGB(0x2A, 0x2E, 0x37) : (c->hover ? C_HOVER : C_FIELD);
  }
  fill_round(dc, 0, 0, w, h, rad, border, border);
  fill_round(dc, bw, bw, w - 2 * bw, h - 2 * bw, rad - bw, fillc, fillc);
}

static LRESULT CALLBACK btn_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  WNDPROC oldp = (WNDPROC)GetPropW(h, BTN_PROP);
  switch (m) {
  case WM_ERASEBKGND: return 1;
  case WM_PAINT: case WM_PRINTCLIENT: {
    PAINTSTRUCT ps; HDC dc = (m == WM_PAINT) ? BeginPaint(h, &ps) : (HDC)w;
    RECT r; GetClientRect(h, &r);
    LONG st = GetWindowLongW(h, GWL_STYLE);
    btn_ctx c;
    c.hover = GetPropW(h, BTN_HOVER) != NULL;
    c.pressed = (SendMessageW(h, BM_GETSTATE, 0, 0) & BST_PUSHED) != 0;
    c.def = (st & BS_TYPEMASK) == BS_DEFPUSHBUTTON;
    c.enabled = IsWindowEnabled(h);
    c.focus = GetFocus() == h;
    c.s = (r.bottom - r.top) / 23.f;
    HDC mem = CreateCompatibleDC(dc);
    HBITMAP bm = CreateCompatibleBitmap(dc, r.right, r.bottom);
    HGDIOBJ ob = SelectObject(mem, bm);
    paint_smooth(mem, 0, 0, r.right, r.bottom, paint_btn_shape, &c);
    WCHAR txt[128]; int n = GetWindowTextW(h, txt, 128);
    HFONT f = (HFONT)SendMessageW(h, WM_GETFONT, 0, 0);
    HGDIOBJ of = SelectObject(mem, f ? (HGDIOBJ)f : GetStockObject(DEFAULT_GUI_FONT));
    SetBkMode(mem, TRANSPARENT);
    SetTextColor(mem, c.enabled ? C_FG : RGB(0x55, 0x5B, 0x66));
    RECT tr = r; if (c.pressed) OffsetRect(&tr, 0, 1);
    DrawTextW(mem, txt, n, &tr, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_HIDEPREFIX);
    SelectObject(mem, of);
    BitBlt(dc, 0, 0, r.right, r.bottom, mem, 0, 0, SRCCOPY);
    SelectObject(mem, ob); DeleteObject(bm); DeleteDC(mem);
    if (m == WM_PAINT) EndPaint(h, &ps);
    return 0;
  }
  case WM_MOUSEMOVE:
    if (!GetPropW(h, BTN_HOVER)) {
      SetPropW(h, BTN_HOVER, (HANDLE)1);
      TRACKMOUSEEVENT t = { sizeof t, TME_LEAVE, h, 0 }; TrackMouseEvent(&t);
      InvalidateRect(h, NULL, FALSE);
    }
    break;
  case WM_MOUSELEAVE:
    RemovePropW(h, BTN_HOVER); InvalidateRect(h, NULL, FALSE);
    break;
  case WM_SETCURSOR:
    if (IsWindowEnabled(h)) { SetCursor(LoadCursor(NULL, IDC_HAND)); return TRUE; }
    break;
  case WM_NCDESTROY: {
    LRESULT r = CallWindowProcW(oldp, h, m, w, l);
    RemovePropW(h, BTN_PROP); RemovePropW(h, BTN_HOVER);
    return r;
  }
  }
  LRESULT r = CallWindowProcW(oldp, h, m, w, l);
  switch (m) {
  case BM_SETSTATE: case BM_SETSTYLE: case WM_ENABLE: case WM_SETTEXT: case WM_SETFOCUS: case WM_KILLFOCUS:
  case WM_LBUTTONDOWN: case WM_LBUTTONUP: case WM_KEYDOWN: case WM_KEYUP: case WM_UPDATEUISTATE:
  case WM_CAPTURECHANGED: case WM_STYLECHANGED:
    InvalidateRect(h, NULL, FALSE);
    break;
  }
  return r;
}

static void skin_button(HWND c) {
  if (!c || GetPropW(c, BTN_PROP)) return;
  LONG t = GetWindowLongW(c, GWL_STYLE) & BS_TYPEMASK;
  if (t != BS_PUSHBUTTON && t != BS_DEFPUSHBUTTON) return;
  WNDPROC old = (WNDPROC)SetWindowLongPtrW(c, GWLP_WNDPROC, (LONG_PTR)btn_proc);
  SetPropW(c, BTN_PROP, (HANDLE)old);
  InvalidateRect(c, NULL, TRUE);
}

/* ======================================================================
 *  Cases à cocher (« Lancer Boomsy », « Supprimer aussi mes sons… »)
 * ====================================================================== */
#define CHK_PROP L"BoomsyChkProc"
#define CHK_HOVER L"BoomsyChkHover"

typedef struct { int checked, hover, enabled; int box; } chk_ctx;
static void paint_chk_box(HDC dc, int w, int h, int k, void *p) {
  chk_ctx *c = (chk_ctx *)p;
  RECT all = { 0, 0, w, h };
  HBRUSH bg = CreateSolidBrush(C_BG); FillRect(dc, &all, bg); DeleteObject(bg);
  int b = c->box * k, rad = b / 3;
  if (c->checked) {
    COLORREF f = c->enabled ? C_ACC : RGB(0x4A, 0x5E, 0x22);
    fill_round(dc, 0, 0, b, b, rad, f, f);
    HPEN pn = CreatePen(PS_SOLID, b / 8 > 1 ? b / 8 : 1, C_BG);   /* coche foncée sur le vert */
    HGDIOBJ op = SelectObject(dc, pn);
    POINT pts[3] = { { b * 27 / 100, b * 52 / 100 }, { b * 43 / 100, b * 68 / 100 }, { b * 74 / 100, b * 34 / 100 } };
    Polyline(dc, pts, 3);
    SelectObject(dc, op); DeleteObject(pn);
  } else {
    COLORREF line = c->hover ? RGB(0x7A, 0x80, 0x8C) : RGB(0x5A, 0x60, 0x6C);
    int bw = k * 3 / 2;
    fill_round(dc, 0, 0, b, b, rad, line, line);
    fill_round(dc, bw, bw, b - 2 * bw, b - 2 * bw, rad - bw, C_FIELD, C_FIELD);
  }
}

static LRESULT CALLBACK chk_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  WNDPROC oldp = (WNDPROC)GetPropW(h, CHK_PROP);
  switch (m) {
  case WM_ERASEBKGND: return 1;
  case WM_PAINT: case WM_PRINTCLIENT: {
    PAINTSTRUCT ps; HDC dc = (m == WM_PAINT) ? BeginPaint(h, &ps) : (HDC)w;
    RECT r; GetClientRect(h, &r);
    HDC mem = CreateCompatibleDC(dc);
    HBITMAP bm = CreateCompatibleBitmap(dc, r.right, r.bottom);
    HGDIOBJ ob = SelectObject(mem, bm);
    HBRUSH bg = CreateSolidBrush(C_BG); FillRect(mem, &r, bg); DeleteObject(bg);
    HFONT f = (HFONT)SendMessageW(h, WM_GETFONT, 0, 0);
    HGDIOBJ of = SelectObject(mem, f ? (HGDIOBJ)f : GetStockObject(DEFAULT_GUI_FONT));
    TEXTMETRICW tm; GetTextMetricsW(mem, &tm);
    chk_ctx c;
    c.checked = SendMessageW(h, BM_GETCHECK, 0, 0) == BST_CHECKED;
    c.hover = GetPropW(h, CHK_HOVER) != NULL;
    c.enabled = IsWindowEnabled(h);
    c.box = tm.tmHeight + 1;
    int by = (r.bottom - c.box) / 2;
    paint_smooth(mem, 0, by, c.box, c.box, paint_chk_box, &c);
    WCHAR txt[512]; int n = GetWindowTextW(h, txt, 512);
    SetBkMode(mem, TRANSPARENT);
    SetTextColor(mem, c.enabled ? C_FG : C_MUTED);
    RECT tr = { c.box + c.box / 2, 0, r.right, r.bottom };
    DrawTextW(mem, txt, n, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_HIDEPREFIX | DT_END_ELLIPSIS);
    SelectObject(mem, of);
    BitBlt(dc, 0, 0, r.right, r.bottom, mem, 0, 0, SRCCOPY);
    SelectObject(mem, ob); DeleteObject(bm); DeleteDC(mem);
    if (m == WM_PAINT) EndPaint(h, &ps);
    return 0;
  }
  case WM_MOUSEMOVE:
    if (!GetPropW(h, CHK_HOVER)) {
      SetPropW(h, CHK_HOVER, (HANDLE)1);
      TRACKMOUSEEVENT t = { sizeof t, TME_LEAVE, h, 0 }; TrackMouseEvent(&t);
      InvalidateRect(h, NULL, FALSE);
    }
    break;
  case WM_MOUSELEAVE: RemovePropW(h, CHK_HOVER); InvalidateRect(h, NULL, FALSE); break;
  case WM_SETCURSOR: if (IsWindowEnabled(h)) { SetCursor(LoadCursor(NULL, IDC_HAND)); return TRUE; } break;
  case WM_NCDESTROY: {
    LRESULT r = CallWindowProcW(oldp, h, m, w, l);
    RemovePropW(h, CHK_PROP); RemovePropW(h, CHK_HOVER);
    return r;
  }
  }
  LRESULT r = CallWindowProcW(oldp, h, m, w, l);
  switch (m) {
  case BM_SETCHECK: case BM_SETSTATE: case WM_ENABLE: case WM_SETTEXT: case WM_SETFOCUS: case WM_KILLFOCUS:
  case WM_LBUTTONDOWN: case WM_LBUTTONUP: case WM_KEYDOWN: case WM_KEYUP: case WM_UPDATEUISTATE: case WM_CAPTURECHANGED:
    InvalidateRect(h, NULL, FALSE);
    break;
  }
  return r;
}

static void skin_check(HWND c) {
  if (!c || GetPropW(c, CHK_PROP)) return;
  LONG t = GetWindowLongW(c, GWL_STYLE) & BS_TYPEMASK;
  if (t != BS_CHECKBOX && t != BS_AUTOCHECKBOX) return;
  WNDPROC old = (WNDPROC)SetWindowLongPtrW(c, GWLP_WNDPROC, (LONG_PTR)chk_proc);
  SetPropW(c, CHK_PROP, (HANDLE)old);
  InvalidateRect(c, NULL, TRUE);
}

typedef struct { int bottom, left; HWND page; } low_find;
static BOOL CALLBACK find_lowest(HWND c, LPARAM p) {
  low_find *f = (low_find *)p;
  /* style WS_VISIBLE plutôt qu'IsWindowVisible : la page est encore cachée quand on l'appelle
     (fonction SHOW), et IsWindowVisible renverrait FAUX pour tous ses éléments. */
  if (GetParent(c) != f->page || !(GetWindowLongW(c, GWL_STYLE) & WS_VISIBLE)) return TRUE;
  RECT r; GetWindowRect(c, &r); MapWindowPoints(NULL, f->page, (POINT *)&r, 2);
  if (r.bottom > f->bottom) { f->bottom = r.bottom; f->left = r.left; }
  return TRUE;
}

/* ======================================================================
 *  Choix de la langue
 * ====================================================================== */
typedef struct { int sel, hover, done, result; float s; HFONT f_title, f_sub, f_btn; HICON icon; } lang_state;
static lang_state L_;
static const WCHAR *L_names[2] = { L"English", L"Français" };
static const int L_ids[2] = { 1033, 1036 };

static void lang_btn_rect(HWND h, int i, RECT *r) {
  RECT c; GetClientRect(h, &c);
  float s = L_.s;
  int m = (int)(24 * s), gap = (int)(12 * s), top = (int)(96 * s), bh = (int)(46 * s);
  int bw = (c.right - 2 * m - gap) / 2;
  r->left = m + i * (bw + gap); r->right = r->left + bw;
  r->top = top; r->bottom = top + bh;
}

typedef struct { HWND h; } lang_paint_ctx;
static void paint_lang_shapes(HDC dc, int w, int h, int k, void *p) {
  HWND hw = ((lang_paint_ctx *)p)->h;
  RECT all = { 0, 0, w, h };
  HBRUSH bg = CreateSolidBrush(C_BG); FillRect(dc, &all, bg); DeleteObject(bg);
  for (int i = 0; i < 2; i++) {
    RECT r; lang_btn_rect(hw, i, &r);
    int sel = (L_.sel == i), hov = (L_.hover == i);
    int rad = (int)(12 * L_.s * k);
    int bw = sel ? (int)(2 * L_.s * k) : (int)(1 * L_.s * k);
    if (bw < k) bw = k;
    COLORREF border = sel ? C_ACC : (hov ? RGB(0x45, 0x4A, 0x56) : C_BORDER);
    COLORREF fillc = hov ? C_HOVER : C_FIELD;
    fill_round(dc, r.left * k, r.top * k, (r.right - r.left) * k, (r.bottom - r.top) * k, rad, border, border);
    fill_round(dc, r.left * k + bw, r.top * k + bw, (r.right - r.left) * k - 2 * bw, (r.bottom - r.top) * k - 2 * bw,
               rad - bw, fillc, fillc);
  }
}

static LRESULT CALLBACK lang_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  switch (m) {
  case WM_PAINT: {
    PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
    RECT c; GetClientRect(h, &c);
    HDC mem = CreateCompatibleDC(dc);
    HBITMAP bm = CreateCompatibleBitmap(dc, c.right, c.bottom);
    HGDIOBJ ob = SelectObject(mem, bm);
    lang_paint_ctx ctx = { h };
    paint_smooth(mem, 0, 0, c.right, c.bottom, paint_lang_shapes, &ctx);
    float s = L_.s;
    int m24 = (int)(24 * s);
    if (L_.icon) DrawIconEx(mem, m24, (int)(26 * s), L_.icon, (int)(40 * s), (int)(40 * s), 0, NULL, DI_NORMAL);
    SetBkMode(mem, TRANSPARENT);
    HGDIOBJ of = SelectObject(mem, L_.f_title);
    SetTextColor(mem, C_FG);
    TextOutW(mem, m24 + (int)(54 * s), (int)(24 * s), L"Choose your language", 20);
    SelectObject(mem, L_.f_sub);
    SetTextColor(mem, C_MUTED);
    TextOutW(mem, m24 + (int)(54 * s), (int)(50 * s), L"Choisissez votre langue", 23);
    SelectObject(mem, L_.f_btn);
    for (int i = 0; i < 2; i++) {
      RECT r; lang_btn_rect(h, i, &r);
      SetTextColor(mem, C_FG);
      DrawTextW(mem, L_names[i], -1, &r, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    }
    SelectObject(mem, of);
    BitBlt(dc, 0, 0, c.right, c.bottom, mem, 0, 0, SRCCOPY);
    SelectObject(mem, ob); DeleteObject(bm); DeleteDC(mem);
    EndPaint(h, &ps);
    return 0;
  }
  case WM_ERASEBKGND: return 1;
  case WM_MOUSEMOVE: {
    POINT pt = { GET_X_LPARAM(l), GET_Y_LPARAM(l) };
    int hov = -1;
    for (int i = 0; i < 2; i++) { RECT r; lang_btn_rect(h, i, &r); if (PtInRect(&r, pt)) hov = i; }
    if (hov != L_.hover) {
      L_.hover = hov; InvalidateRect(h, NULL, FALSE);
      TRACKMOUSEEVENT t = { sizeof t, TME_LEAVE, h, 0 }; TrackMouseEvent(&t);
    }
    return 0;
  }
  case WM_MOUSELEAVE: L_.hover = -1; InvalidateRect(h, NULL, FALSE); return 0;
  case WM_SETCURSOR:
    if (LOWORD(l) == HTCLIENT && L_.hover >= 0) { SetCursor(LoadCursor(NULL, IDC_HAND)); return TRUE; }
    break;
  case WM_LBUTTONUP:
    if (L_.hover >= 0) { L_.result = L_ids[L_.hover]; L_.done = 1; DestroyWindow(h); }
    return 0;
  case WM_KEYDOWN:
    if (w == VK_LEFT || w == VK_RIGHT || w == VK_TAB || w == VK_UP || w == VK_DOWN) { L_.sel = !L_.sel; InvalidateRect(h, NULL, FALSE); }
    else if (w == VK_RETURN || w == VK_SPACE) { L_.result = L_ids[L_.sel]; L_.done = 1; DestroyWindow(h); }
    else if (w == VK_ESCAPE) { L_.result = 0; L_.done = 1; DestroyWindow(h); }
    return 0;
  case WM_CLOSE: L_.result = 0; L_.done = 1; DestroyWindow(h); return 0;
  }
  return DefWindowProcW(h, m, w, l);
}

static int pick_language(int def) {
  ZeroMemory(&L_, sizeof L_);
  L_.sel = (def == 1036) ? 1 : 0;  /* anglais par défaut */
  L_.hover = -1;
  HDC sdc = GetDC(NULL);
  L_.s = GetDeviceCaps(sdc, LOGPIXELSY) / 96.f;
  ReleaseDC(NULL, sdc);
  float s = L_.s;
  L_.f_title = make_font((int)(18 * s), FW_SEMIBOLD, L"Segoe UI");
  L_.f_sub = make_font((int)(13 * s), FW_NORMAL, L"Segoe UI");
  L_.f_btn = make_font((int)(15 * s), FW_SEMIBOLD, L"Segoe UI");
  /* icône de l'installateur (ressource 103 de NSIS) */
  L_.icon = (HICON)LoadImageW(GetModuleHandleW(NULL), MAKEINTRESOURCEW(103), IMAGE_ICON,
                              (int)(48 * s), (int)(48 * s), LR_DEFAULTCOLOR);

  WNDCLASSW wc = { 0 };
  wc.lpfnWndProc = lang_proc; wc.hInstance = g_mod; wc.lpszClassName = L"BoomsyLang";
  wc.hCursor = LoadCursor(NULL, IDC_ARROW);
  wc.hIcon = L_.icon;
  RegisterClassW(&wc);

  RECT r = { 0, 0, (int)(380 * s), (int)(166 * s) };
  DWORD style = WS_POPUP | WS_CAPTION | WS_SYSMENU;
  AdjustWindowRectEx(&r, style, FALSE, 0);
  int ww = r.right - r.left, wh = r.bottom - r.top;
  RECT wa; SystemParametersInfoW(SPI_GETWORKAREA, 0, &wa, 0);
  HWND h = CreateWindowExW(0, L"BoomsyLang", L"Boomsy", style,
                           wa.left + (wa.right - wa.left - ww) / 2, wa.top + (wa.bottom - wa.top - wh) / 2,
                           ww, wh, NULL, NULL, g_mod, NULL);
  if (!h) return def;
  if (L_.icon) { SendMessageW(h, WM_SETICON, ICON_BIG, (LPARAM)L_.icon); SendMessageW(h, WM_SETICON, ICON_SMALL, (LPARAM)L_.icon); }
  dark_titlebar(h);
  ShowWindow(h, SW_SHOW);
  SetForegroundWindow(h);
  MSG msg;
  while (!L_.done && GetMessageW(&msg, NULL, 0, 0) > 0) {
    TranslateMessage(&msg);
    DispatchMessageW(&msg);
  }
  DeleteObject(L_.f_title); DeleteObject(L_.f_sub); DeleteObject(L_.f_btn);
  UnregisterClassW(L"BoomsyLang", g_mod);
  return L_.result;
}

/* ======================================================================
 *  Fonctions exportées
 * ====================================================================== */
static UINT_PTR plugin_cb(int msg) {
  if (msg == NSPIM_UNLOAD || msg == NSPIM_GUIUNLOAD) { stop_audio(); remove_ui(); }
  return 0;
}

__declspec(dllexport) void __cdecl Lang(HWND hwndParent, int string_size, LPWSTR variables,
                                        stack_t **stacktop, extra_parameters *extra) {
  (void)hwndParent; (void)variables; (void)extra;
  g_strsize = string_size; g_stack = stacktop;
  WCHAR def[16]; popstr(def, 16);
  int r = pick_language(_wtoi(def));
  if (!r) { pushstr(L"cancel"); return; }
  WCHAR out[16]; wsprintfW(out, L"%d", r);
  pushstr(out);
}

__declspec(dllexport) void __cdecl Play(HWND hwndParent, int string_size, LPWSTR variables,
                                        stack_t **stacktop, extra_parameters *extra) {
  (void)variables;
  g_strsize = string_size; g_stack = stacktop;
  WCHAR path[MAX_PATH], credit[256], vol[16];
  popstr(path, MAX_PATH); popstr(credit, 256); popstr(vol, 16);
  if (g_thread) return;
  keep_loaded(extra);
  int v = _wtoi(vol); if (v < 0) v = 0; if (v > 100) v = 100;
  g_target = v;
  if (!load_wav(path)) return;
  g_evt = CreateEventW(NULL, FALSE, FALSE, NULL);
  if (waveOutOpen(&g_wo, WAVE_MAPPER, &g_fmt, (DWORD_PTR)g_evt, 0, CALLBACK_EVENT) != MMSYSERR_NOERROR) {
    g_wo = NULL; stop_audio(); return;
  }
  g_gain = 0.f; g_pos = 0; g_muted = 0; g_run = 1;
  g_thread = CreateThread(NULL, 0, audio_thread, NULL, 0, NULL);
  if (hwndParent) create_ui(hwndParent, credit);
}

__declspec(dllexport) void __cdecl SkinPage(HWND hwndParent, int string_size, LPWSTR variables,
                                            stack_t **stacktop, extra_parameters *extra) {
  (void)hwndParent; (void)variables;
  g_strsize = string_size; g_stack = stacktop;
  WCHAR hs[32]; popstr(hs, 32);
  HWND page = (HWND)(INT_PTR)_wtoi(hs);
  keep_loaded(extra);
  if (page && IsWindow(page)) EnumChildWindows(page, skin_child, 0);
}

/* Ajoute une case à cocher sous le dernier élément de la page : AddCheck <page> "<texte>" <0|1> -> hwnd */
__declspec(dllexport) void __cdecl AddCheck(HWND hwndParent, int string_size, LPWSTR variables,
                                            stack_t **stacktop, extra_parameters *extra) {
  (void)hwndParent; (void)variables;
  g_strsize = string_size; g_stack = stacktop;
  WCHAR hs[32], txt[512], on[8];
  popstr(hs, 32); popstr(txt, 512); popstr(on, 8);
  keep_loaded(extra);
  HWND page = (HWND)(INT_PTR)_wtoi(hs);
  if (!page || !IsWindow(page)) { pushstr(L"0"); return; }
  low_find lf = { 0, 0, page };
  EnumChildWindows(page, find_lowest, (LPARAM)&lf);
  RECT pr; GetClientRect(page, &pr);
  HFONT f = (HFONT)SendMessageW(page, WM_GETFONT, 0, 0);
  HDC dc = GetDC(page);
  HGDIOBJ of = SelectObject(dc, f ? (HGDIOBJ)f : GetStockObject(DEFAULT_GUI_FONT));
  TEXTMETRICW tm; GetTextMetricsW(dc, &tm);
  SelectObject(dc, of); ReleaseDC(page, dc);
  int hgt = tm.tmHeight + tm.tmHeight / 2 + 4;
  HWND c = CreateWindowExW(0, L"BUTTON", txt, WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_AUTOCHECKBOX,
                           lf.left, lf.bottom + tm.tmHeight, pr.right - lf.left - 4, hgt, page,
                           (HMENU)(INT_PTR)0x5A10, NULL, NULL);
  if (!c) { pushstr(L"0"); return; }
  if (f) SendMessageW(c, WM_SETFONT, (WPARAM)f, TRUE);
  SendMessageW(c, BM_SETCHECK, _wtoi(on) ? BST_CHECKED : BST_UNCHECKED, 0);
  skin_check(c);
  WCHAR out[32]; wsprintfW(out, L"%d", (int)(INT_PTR)c);
  pushstr(out);
}

/* Petit texte gris dessiné par nous-mêmes (ne dépend pas des couleurs de la fenêtre parente) */
static LRESULT CALLBACK label_proc(HWND h, UINT m, WPARAM w, LPARAM l) {
  switch (m) {
  case WM_ERASEBKGND: return 1;
  case WM_PAINT: {
    PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
    RECT r; GetClientRect(h, &r);
    HBRUSH bg = CreateSolidBrush(C_BG); FillRect(dc, &r, bg); DeleteObject(bg);
    HFONT f = (HFONT)GetPropW(h, L"BoomsyFont");
    HGDIOBJ of = SelectObject(dc, f ? (HGDIOBJ)f : GetStockObject(DEFAULT_GUI_FONT));
    WCHAR t[256]; int n = GetWindowTextW(h, t, 256);
    SetBkMode(dc, TRANSPARENT); SetTextColor(dc, C_MUTED);
    DrawTextW(dc, t, n, &r, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
    SelectObject(dc, of);
    EndPaint(h, &ps);
    return 0;
  }
  case WM_SETFONT: SetPropW(h, L"BoomsyFont", (HANDLE)w); if (l) InvalidateRect(h, NULL, TRUE); return 0;
  case WM_NCHITTEST: return HTTRANSPARENT;
  case WM_NCDESTROY: RemovePropW(h, L"BoomsyFont"); break;
  }
  return DefWindowProcW(h, m, w, l);
}

/* Remplace le texte « QRN Systems • Boomsy x.y.z » de Windows (deux copies superposées, l'une grisée)
   par une seule copie nette, en gris de l'app. */
static void replace_branding(HWND parent) {
  HWND a = GetDlgItem(parent, 1028), b = GetDlgItem(parent, 1256);
  if (!a || GetPropW(parent, L"BoomsyBrand")) return;
  WCHAR t[256]; GetWindowTextW(a, t, 256);
  if (!t[0] && b) GetWindowTextW(b, t, 256);
  RECT r; GetWindowRect(a, &r); MapWindowPoints(NULL, parent, (POINT *)&r, 2);
  HFONT f = (HFONT)SendMessageW(a, WM_GETFONT, 0, 0);
  HDC dc = GetDC(parent);
  HGDIOBJ of = SelectObject(dc, f ? (HGDIOBJ)f : GetStockObject(DEFAULT_GUI_FONT));
  SIZE ts = { 0, 0 }; GetTextExtentPoint32W(dc, t, lstrlenW(t), &ts);
  SelectObject(dc, of); ReleaseDC(parent, dc);
  WNDCLASSW wc = { 0 };
  wc.lpfnWndProc = label_proc; wc.hInstance = g_mod; wc.lpszClassName = L"BoomsyLabel";
  RegisterClassW(&wc);
  int w = ts.cx + 8, hgt = ts.cy + 2, cy = (r.top + r.bottom) / 2;
  HWND lbl = CreateWindowExW(0, L"BoomsyLabel", t, WS_CHILD | WS_VISIBLE | WS_CLIPSIBLINGS,
                             r.left, cy - hgt / 2, w, hgt, parent, (HMENU)(INT_PTR)0x5A04, g_mod, NULL);
  if (!lbl) return;
  if (f) SendMessageW(lbl, WM_SETFONT, (WPARAM)f, FALSE);
  SetWindowPos(lbl, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
  ShowWindow(a, SW_HIDE);
  if (b) ShowWindow(b, SW_HIDE);
  SetPropW(parent, L"BoomsyBrand", (HANDLE)lbl);
}

/* Boutons du bas de la fenêtre (Précédent 3, Suivant 1, Annuler 2). */
__declspec(dllexport) void __cdecl SkinWindow(HWND hwndParent, int string_size, LPWSTR variables,
                                              stack_t **stacktop, extra_parameters *extra) {
  (void)variables; (void)stacktop;
  g_strsize = string_size;
  keep_loaded(extra);
  if (!hwndParent) return;
  /* on agrandit le bas de la fenêtre et on descend les boutons : la ligne
     « QRN Systems … ♪ Musique » ne touche plus les boutons */
  if (!GetPropW(hwndParent, L"BoomsyGrown")) {
    SetPropW(hwndParent, L"BoomsyGrown", (HANDLE)1);
    HWND b1 = GetDlgItem(hwndParent, 1);
    RECT rb; GetWindowRect(b1, &rb);
    int d = MulDiv(rb.bottom - rb.top, 18, 23);   /* ≈ 18 px à 100 % */
    RECT rw; GetWindowRect(hwndParent, &rw);
    SetWindowPos(hwndParent, NULL, rw.left, rw.top - d / 2, rw.right - rw.left, rw.bottom - rw.top + d,
                 SWP_NOZORDER | SWP_NOACTIVATE);
    for (int id = 1; id <= 3; id++) {
      HWND b = GetDlgItem(hwndParent, id);
      if (!b) continue;
      RECT r; GetWindowRect(b, &r); MapWindowPoints(NULL, hwndParent, (POINT *)&r, 2);
      SetWindowPos(b, NULL, r.left, r.top + d, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
    }
    /* la ligne « QRN Systems … » descend aussi (de moitié) : sur l'accueil et la fin,
       la page la recouvrait en partie */
    HWND brand = GetDlgItem(hwndParent, 1028);
    if (brand) {
      RECT rbr; GetWindowRect(brand, &rbr); MapWindowPoints(NULL, hwndParent, (POINT *)&rbr, 2);
      int cy = (rbr.top + rbr.bottom) / 2, k = rb.bottom - rb.top;
      line_find lf = { cy - k / 2, cy + k / 2, NULL };
      EnumChildWindows(hwndParent, find_line, (LPARAM)&lf);
      /* la ligne gravée blanche au-dessus de « QRN Systems • Boomsy » jurait sur le fond sombre : on la cache */
      if (lf.found) ShowWindow(lf.found, SW_HIDE);
      EnumChildWindows(hwndParent, hide_line, (LPARAM)hwndParent);
      HWND row[2] = { brand, GetDlgItem(hwndParent, 1256) };
      for (int i = 0; i < 2; i++) {
        if (!row[i]) continue;
        RECT r; GetWindowRect(row[i], &r); MapWindowPoints(NULL, hwndParent, (POINT *)&r, 2);
        SetWindowPos(row[i], HWND_TOP, r.left, r.top + d / 2, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE);
      }
    }
  }
  replace_branding(hwndParent);
  for (int id = 1; id <= 3; id++) skin_button(GetDlgItem(hwndParent, id));
}

__declspec(dllexport) void __cdecl Stop(HWND hwndParent, int string_size, LPWSTR variables,
                                        stack_t **stacktop, extra_parameters *extra) {
  (void)hwndParent; (void)string_size; (void)variables; (void)stacktop; (void)extra;
  stop_audio();
  remove_ui();
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) {
  (void)r;
  if (reason == DLL_PROCESS_ATTACH) { g_mod = h; DisableThreadLibraryCalls(h); }
  return TRUE;
}
