# LCARS swoop prompt — a switchable prompt that renders your prompt segments as an
# LCARS bar: color chips (dark text on their own accent) finishing with the path as a
# label chip (the bar's accent as text, cut into black), framed by a swoop elbow +
# a round cap.
#
# Nomenclature (docs/lcars-design.md, "chip"): bar = colored cells, swoop = left elbow
# + stem, cap = right round end. A CHIP is a labeled segment in a bar, of two kinds —
# a COLOR chip is a solid segment in its own accent carrying a dark label (git, venv,
# python, aws, error); a LABEL chip is the bar's own accent as text cut into black,
# reserved for the frame's own title, which here is the path. NOTCH does not name a
# chip: it is the one-column vertical accent stripe standing before a cap, and nothing
# in this file draws one (lcarcat-kvp). The old Style-A / Style-B names are gone.
#
# Flat parts are terminal cells; only the curved ends (elbow/cap) are kitty images.
# Depends on nothing from prompt.zsh. Toggle with:  lcarsprompt on | off | (toggle)
#
# This file is the RENDER layer. It draws; it does not decide what the prompt
# knows. Segment values (git, venv, python, aws, cwd), the OSC 133 command
# boundaries and the OSC 7447 chip feed all live in zsh/lcars_prompt_data.zsh,
# which this file sources and installs itself into. One source of truth for
# prompt *data*, with kitty graphics as a consumer sitting on top of it.
#
# The consequence worth knowing: the data layer works with this file absent
# (that is what :LcarsTerm uses), but this file cannot work without the data
# layer. It reads the _LCARS_S_* state the data layer gathered.

zmodload zsh/datetime 2>/dev/null
autoload -Uz add-zsh-hook

_LCARS_DIR=${HOME}/.config/kitty/lcars
_LCARS_ELBOW=5          # cols reserved for the left elbow image
_LCARS_CAP=2            # cols reserved for the right cap image; recomputed per cell size
                        # by _lcars_cap_cols (the generator decides, not this constant)
_LCARS_FRAME=3          # elbow image rows: bar(2) + stem(1) w/ inner fillet; regen if changed

# Swoop end-cap images. gen_swoops.py names each PNG for its inputs (kind, orientation,
# facing edge, bar color, and cell/pixel size) so variants coexist instead of overwriting
# one name. The filename embeds cellw x cellh pixels; kitty aspect-fits the PNG into the
# cell box (cols*cellw × rows*cellh) and, on any mismatch, centers on the constraining
# axis — producing a 1-2 device-pixel left inset that misaligns the elbow stem from any
# plain bg cell at the same column. To keep the inset at zero we build these paths from
# kitty's *actual* cell dimensions at prompt enable (and after WINCH, e.g. font zoom /
# display change), regenerating on-demand via gen_swoops.py if a matching-size set isn't
# already on disk. See _lcars_ensure_assets below.
# elbow-left + cap-right are always used; the -right elbow / -left cap are used only by the
# (currently disabled) split-swoop feature — see _LCARS_SPLIT_SWOOP below.
_LCARS_CW=19            # cell width  in device px; overwritten by _lcars_probe_cell_size
_LCARS_CH=38            # cell height in device px; overwritten by _lcars_probe_cell_size
_LCARS_COLOR=9999ff     # bar hex (matches _LC_O)
_LCARS_GEN_PY=${_LCARS_DIR}/gen_swoops.py
# Filenames are (re)built by _lcars_set_asset_paths; the defaults below just seed something
# valid so the variables exist before the first probe.
# Columns a 2-row round cap spans at the current cell size. Must equal
# round_cap_cols(2, cellw, cellh) in gen_swoops.py, which is what names the file:
# max(1, round(cellh / cellw)), with Python's round-half-to-even. A fixed 2 held
# only while cells were about 1:2; Iosevka's 11x28 gives 2.55 -> 3, so the prompt
# asked for a 2x2 file the generator never writes (lcarcat-nqx).
_lcars_cap_cols() {
  local -i q=$(( _LCARS_CH / _LCARS_CW )) r=$(( _LCARS_CH % _LCARS_CW ))
  if (( 2 * r > _LCARS_CW || (2 * r == _LCARS_CW && q % 2) )); then (( q++ )); fi
  (( q < 1 )) && q=1
  _LCARS_CAP=$q
}
_lcars_set_asset_paths() {
  _lcars_cap_cols
  _LCARS_ELBOW_LEFT="$_LCARS_DIR/elbow-top-left-${_LCARS_COLOR}-${_LCARS_ELBOW}x${_LCARS_FRAME}cells-${_LCARS_CW}x${_LCARS_CH}pixels.png"
  _LCARS_ELBOW_RIGHT="$_LCARS_DIR/elbow-top-right-${_LCARS_COLOR}-${_LCARS_ELBOW}x${_LCARS_FRAME}cells-${_LCARS_CW}x${_LCARS_CH}pixels.png"
  _LCARS_CAP_LEFT="$_LCARS_DIR/cap-round-left-${_LCARS_COLOR}-${_LCARS_CAP}x2cells-${_LCARS_CW}x${_LCARS_CH}pixels.png"
  _LCARS_CAP_RIGHT="$_LCARS_DIR/cap-round-right-${_LCARS_COLOR}-${_LCARS_CAP}x2cells-${_LCARS_CW}x${_LCARS_CH}pixels.png"
}
_lcars_set_asset_paths

# ---- shared headless data layer -------------------------------------------
# Sourced from alongside this file so a deployed copy and a repo copy each pick
# up their own sibling rather than crossing over.
source "${0:A:h}/lcars_prompt_data.zsh"

# ---- split-swoop feature toggle (RETIRED — the double swoop is unbuildable) -------------
# When enabled, the prompt queries its kitty pane's neighbors (via `kitty @ ls`, cached +
# refreshed on SIGWINCH) and swaps the round cap on any pane-abutting edge for a mirrored
# elbow, so adjacent panes' elbows meet over the divider as a double swoop; a solo pane's
# elbow side then follows $_LCARS_STEM_SIDE.
#
# It is off, and it stays off: the double swoop cannot be finished. Each kitty pane is its
# own cell lattice — kitty gives a pane whole cells and puts the leftover sub-cell pixels
# between the panes, so the two elbows are separated by a seam of continuously varying
# sub-cell width and never meet. Measured 2026-09-11 at OS-window widths 1700/1705/1710px:
# pane-2 lattice offsets of 9px, 14px, 0px of a 19px cell (`lcarcat-qbg`; the rule is
# docs/lcars-design.md #11). That is very likely the real reason it "never fully drew the
# right-edge stem/fillet" — there is nothing on the other side of the seam to draw against.
# The ~50ms query and the WINCH trap were the visible costs; this is the reason.
#
# Flipping this to 1 still works mechanically — you get mirrored elbows facing each other
# across the gap — but the joint they are supposed to form does not exist at any window
# size except by coincidence. The machinery below (_lcars_detect_pane, TRAPWINCH, the
# elbow/cap selection, the id2/id3 transmit) is kept for its *other* half: knowing which
# edges abut another pane is still the right input for a per-pane, self-framing grammar
# (lcarcat-05h.5), which is what a split-aware prompt should do instead. With the flag off
# the bar is always left-elbow + right-cap.
_LCARS_SPLIT_SWOOP=          # empty = disabled; see above before setting it to 1
: ${_LCARS_STEM_SIDE:=left}  # solo-pane elbow side, only consulted when split-swoop is on

# LCARS palette as SGR truecolor bodies
_LC_O='153;153;255'     # bar base (periwinkle — muted so the chips pop; was orange 255;153;0)
_LC_LIL='204;153;204'   # venv chip
_LC_PERI='102;153;204'  # python chip (deep sky — separates from venv violet)
_LC_GOLD='255;204;102'  # git chip
_LC_RED='255;51;0'      # error chip / failure LED (red-alert)
_LC_OK='153;204;153'    # success LED (sage green)
_LC_AWS='255;153;51'    # AWS chip (orange)
_LC_W='255;255;198'     # nested text
_LC_DIM='120;120;140'   # timestamps
# LED colors: start = _LC_PERI (sky, neutral), end = _LC_OK (ok) / _LC_RED (fail)

# git chip labels (_LC_GIT_STAGED/MODIFIED/UNTRACKED) live in the data layer:
# they travel on the wire, so both consumers have to agree on them.
# ---- toolkit: raw SGR + spacing + image placement --------------------------
_lc_bg()    { print -n -- "\e[48;2;${1}m"; }
_lc_fg()    { print -n -- "\e[38;2;${1}m"; }
_lc_blk()   { print -n -- "\e[48;2;0;0;0m"; }
_lc_rst()   { print -n -- "\e[0m"; }
_lc_sp()    { print -n -- "${(l:$1:)}"; }                 # $1 spaces
_lc_rjust() { print -n -- "${(l:$(($1-${#2})):)}$2"; }    # right-justify $2 in width $1
_lc_col()   { printf '\e[%dG' "$1"; }                     # absolute column
_lc_down()  { printf '\e[%dB' "${1:-1}"; }

# ---- kitty Unicode placeholders (reflow-safe image cells) -------------------
# The elbow/cap curves are drawn as kitty *Unicode placeholders* rather than
# cursor-anchored (a=T) images. A placeholder is a real text cell holding U+10EEEE
# plus a (row,col) combining diacritic; kitty paints the referenced image's matching
# grid cell into it. Because the cell lives in the text stream, it reflows and scrolls
# with its bar on a pane resize — fixing the "dangling elbow" in scrollback that plain
# a=T placements leave behind (they stay pinned to the draw-time screen cell).
#
# Each image is transmitted ONCE with a fixed id and a virtual placement (U=1) sized in
# cells (c×r); the diacritics below index that c×r grid. The image id rides the cell's
# foreground color (\e[38;5;<id>m), so ids must stay < 256.
_LC_PH=$'\U0010EEEE'                                       # the placeholder codepoint
# rowcolumn diacritics 0..4 (kitty's fixed table): U+0305 030D 030E 0310 0312.
# We only need 3 rows (elbow) and up to 5 cols (elbow width).
_LC_RD=( $'\u0305' $'\u030d' $'\u030e' $'\u0310' $'\u0312' )
_lc_ph() {  # $1 image-id  $2 grid-row (0-based)  $3 ncols  [$4 flat-col]
  # Emit one row of placeholder cells. Cells default to a black background (shows through
  # the image's transparent corners = the LCARS void). $4, if given, is the column that
  # butts against the flat bar (the elbow's outer edge, or a cap's flat side): it gets the
  # bar-color bg instead, so a sub-pixel seam between the image cell and the abutting bar
  # cells blends into the bar rather than showing a 1px black gap.
  local -i id=$1 gr=$2 n=$3 flat=${4:--1} x
  print -n -- "\e[38;5;${id}m"                            # fg carries the image id (persists)
  for (( x=0; x<n; x++ )); do
    (( x == flat )) && _lc_bg "$_LC_O" || _lc_blk
    print -n -- "${_LC_PH}${_LC_RD[gr+1]}${_LC_RD[x+1]}"
  done
  print -n -- "\e[0m"
}
# Chunk size for direct transmission: kitty caps a graphics escape at 4096 bytes of
# base64 payload, so anything larger must be split across continuation escapes.
_LC_GR_CHUNK=4096

_lc_transmit() {  # $1 path  $2 id  $3 cols  $4 rows — transmit + create a virtual placement
  # t=d sends the PNG BYTES inline (base64 of the file contents). Two reasons, both
  # real bugs we have hit or nearly hit:
  #
  #  1. Race-free. t=f hands kitty a PATH and kitty opens/mmaps it on its own schedule.
  #     Rewrite that file underneath a live mapping and kitty faults past a truncated
  #     EOF and takes SIGBUS — which is exactly the 2026-08-26 crash (lcarcat-46w).
  #     deploy.sh and gen_swoops.py now write atomically so the mapping stays valid,
  #     but with t=d kitty never opens the file at all, so the hazard cannot recur
  #     here regardless. (The atomic writes are still needed: nvim's image.nvim
  #     consumer is handed paths.)
  #  2. Synchronous. kitty has all the data in one read and processes it before the
  #     next write arrives, so the placeholder cells drawn immediately after are
  #     guaranteed to find the image registered. t=f could miss the first draw.
  #
  # This is what docs/kitty-graphics.md has always described; the code said t=f from
  # the initial commit. Now they agree.
  local b; b=$(base64 < "$1" 2>/dev/null | tr -d '\n')
  [[ -n $b ]] || return 1

  local -i n=${#b}
  if (( n <= _LC_GR_CHUNK )); then
    printf '\e_Ga=T,U=1,i=%d,f=100,t=d,c=%d,r=%d,q=2;%s\e\\' "$2" "$3" "$4" "$b"
    return 0
  fi

  # Multi-chunk: control data rides the first escape only, m=1 means "more follows",
  # m=0 closes the sequence. Our current assets are ~2KB of base64 and never reach
  # this path, but a large font (bigger cells -> bigger PNGs) would.
  local -i off=$(( _LC_GR_CHUNK + 1 ))
  printf '\e_Ga=T,U=1,i=%d,f=100,t=d,c=%d,r=%d,q=2,m=1;%s\e\\' \
    "$2" "$3" "$4" "${b[1,_LC_GR_CHUNK]}"
  while (( n - off + 1 > _LC_GR_CHUNK )); do
    printf '\e_Gm=1;%s\e\\' "${b[off,off + _LC_GR_CHUNK - 1]}"
    (( off += _LC_GR_CHUNK ))
  done
  printf '\e_Gm=0;%s\e\\' "${b[off,n]}"
}
# Fixed image ids: 1 elbow-left, 2 elbow-right, 3 cap-left, 4 cap-right. The c×r grid is
# in cells, but the PNG dimensions have to match the actual cell.width × cell.height that
# kitty reports (otherwise kitty aspect-fits and inserts a centering inset — see the
# _LCARS_CW/_LCARS_CH probe path). On a WINCH that changes cell size (font zoom, display
# change) _lcars_prompt_precheck clears _LCARS_IMAGES_SENT so we retransmit the correctly-
# sized PNGs. ids 2/3 are only needed by the split-swoop feature, so they're transmitted
# only when it's enabled.
_lcars_transmit_images() {
  [[ -n $_LCARS_IMAGES_SENT ]] && return
  _lc_transmit "$_LCARS_ELBOW_LEFT" 1 "$_LCARS_ELBOW" "$_LCARS_FRAME"
  _lc_transmit "$_LCARS_CAP_RIGHT"  4 "$_LCARS_CAP"   2
  if [[ -n $_LCARS_SPLIT_SWOOP ]]; then
    _lc_transmit "$_LCARS_ELBOW_RIGHT" 2 "$_LCARS_ELBOW" "$_LCARS_FRAME"
    _lc_transmit "$_LCARS_CAP_LEFT"    3 "$_LCARS_CAP"   2
  fi
  _LCARS_IMAGES_SENT=1
}

# ---- cell-size probe + on-demand asset regen ------------------------------
# kitty reports the pixel size of one cell in response to CSI 16t; the reply is
#   ESC [ 6 ; <height> ; <width> t
# (VT terminals with WINDOW_MANIPULATION 16). On HiDPI kitty answers in device
# pixels — the same unit its graphics renderer uses internally — so no scaling is
# needed. We stash the numbers in _LCARS_CW/_LCARS_CH, then rebuild the filename
# constants so they match. On mismatch, generate the missing set via gen_swoops.py
# so the shell doesn't paint a broken elbow while assets are being made.
#
# Failure modes handled: no reply within timeout (keep previous dims); reply parses
# but the dims are unchanged (no-op); dims changed but gen_swoops.py can't run
# (log to stderr, keep old paths so we render *something*).
_lcars_probe_cell_size() {
  _lcars_graphics_ok || return
  # Emit the CSI 16t query and read the reply back. `read -rsd 't'` reads raw bytes
  # (no backslash processing) with terminal echo suppressed (-s → tcsetattr ~ECHO,
  # so kitty's escape reply is NOT painted on-screen) up to and stripping the
  # terminating 't'. -t 0.5 keeps this from hanging on non-kitty terminals or when
  # a stray CSI response has already been swallowed.
  local reply
  print -n -- $'\e[16t'
  # zsh read flags: -s silent (suppresses echo of the tty response), -d 't' reads
  # up to and strips the terminating 't', -t 0.5 fails fast on non-kitty terminals.
  IFS= read -s -d 't' -t 0.5 reply 2>/dev/null || return
  # Expected reply body (with the 't' stripped by -d 't'): "ESC[6;<h>;<w>".
  # Reject anything that doesn't match — a mixed-in keystroke can otherwise poison
  # the parse and we'd rather keep the old dims than jump to garbage.
  local new_h new_w
  if [[ $reply =~ $'\e\\[6;([0-9]+);([0-9]+)$' ]]; then
    new_h=$match[1]; new_w=$match[2]
  else
    return
  fi
  (( new_w > 0 && new_h > 0 )) || return
  if [[ $new_w != $_LCARS_CW || $new_h != $_LCARS_CH ]]; then
    _LCARS_CW=$new_w
    _LCARS_CH=$new_h
    _lcars_set_asset_paths
    _LCARS_IMAGES_SENT=          # force retransmit at the new pixel dims
  fi
}

# Regenerate the elbow/cap PNG set for the current $_LCARS_CW × $_LCARS_CH if any file is
# missing. Called after every probe (cheap: filereadable checks + one uv invocation only
# on miss). The generator writes a full set (all elbow/cap/swoop/hcap/corner variants);
# we only care that the four the prompt uses exist.
_lcars_ensure_assets() {
  local -a needed
  needed=(
    "$_LCARS_ELBOW_LEFT" "$_LCARS_ELBOW_RIGHT"
    "$_LCARS_CAP_LEFT"   "$_LCARS_CAP_RIGHT"
  )
  local f missing=
  for f in "${needed[@]}"; do
    [[ -r $f ]] || { missing=1; break; }
  done
  [[ -z $missing ]] && return 0
  # Generator sits alongside the assets. Requires `uv` on PATH (see kitty-gui-path memory).
  if [[ ! -x $(command -v uv 2>/dev/null) ]] || [[ ! -r $_LCARS_GEN_PY ]]; then
    print -u2 -- "lcars: cannot regenerate elbows for ${_LCARS_CW}x${_LCARS_CH} cells (need uv + $_LCARS_GEN_PY)"
    return 1
  fi
  uv run --with pillow "$_LCARS_GEN_PY" \
    --color "$_LCARS_COLOR" --outdir "$_LCARS_DIR" \
    --cellw "$_LCARS_CW" --cellh "$_LCARS_CH" >/dev/null 2>&1
  # Verify the four we need now exist; if the generator's naming ever drifts, we want
  # to know here rather than emit an escape sequence pointing at a missing file.
  for f in "${needed[@]}"; do
    [[ -r $f ]] || { print -u2 -- "lcars: regen ran but asset missing: $f"; return 1; }
  done
  return 0
}

_lcars_graphics_ok() {
  # Standard case: direct kitty shell
  [[ -n $KITTY_WINDOW_ID && -z $TMUX && -z $SSH_TTY && $TERM == *kitty* ]] && return 0
  # nvim :terminal case: nvim overrides $TERM but kitty graphics still work via
  # the inherited $KITTY_WINDOW_ID. $NVIM is set by nvim to its socket path.
  [[ -n $KITTY_WINDOW_ID && -z $TMUX && -z $SSH_TTY && -n $NVIM ]] && return 0
  return 1
}

# ---- pane position: is there a split to our right? --------------------------
# NOTE: dormant unless _LCARS_SPLIT_SWOOP is set (retired by default — see the flag). precmd
# only calls this when the flag is on. Kept because pane adjacency is still worth knowing:
# a per-pane frame grammar wants "is this edge a window edge or a pane edge?" even though
# nothing may be drawn *across* the edge.
#
# In a vsplit, a left pane's divider-facing (right) edge swaps its round cap for a
# mirrored elbow so the bar sweeps down into the (orange) kitty border, meeting the
# right pane's existing left elbow -> a double swoop across the divider. The right
# pane needs no change (its left elbow already hugs the divider). That meeting is the
# part that cannot be made to happen: the panes' lattices are offset by a varying
# sub-cell amount, so the two halves are always separated by a seam of changing width.
#
# kitty @ ls exposes each window's `neighbors` ({left|right|top|bottom: [ids]}); we
# read the is_self window's. The query is ~50ms, so we cache it and only refresh on
# SIGWINCH (split/close/resize all resize the pane and fire WINCH).
_lcars_detect_pane() {
  _LCARS_HAS_LEFT= _LCARS_HAS_RIGHT=
  _lcars_graphics_ok || return
  [[ -n $KITTY_LISTEN_ON ]] || return
  local sides
  sides=$(kitty @ --to "$KITTY_LISTEN_ON" ls 2>/dev/null | python3 -c '
import sys, json
try: d = json.load(sys.stdin)
except Exception: raise SystemExit
for osw in d:
  for t in osw.get("tabs", []):
    for w in t.get("windows", []):
      if w.get("is_self"):
        print(" ".join(w.get("neighbors", {}).keys())); raise SystemExit
') || return
  [[ $sides == *left*  ]] && _LCARS_HAS_LEFT=1
  [[ $sides == *right* ]] && _LCARS_HAS_RIGHT=1
}
TRAPWINCH() { _LCARS_PANE_DIRTY=1; _LCARS_CELL_DIRTY=1 }   # coalesce; precmd recomputes lazily when dirty

# ---- segment values (plain text) -------------------------------------------
# _lcars_git_branch / _lcars_git_counts / _lcars_py_seg / _lcars_venv_seg are in
# the data layer — they produce values, not pixels. What is left here is the one
# genuinely render-only formatter.

# Compact branch + indicators, for the plain non-graphics fallback prompt only.
# Args: <branch> <staged> <modified> <untracked>. The caller has already
# gathered these (see the shared segment block in _lcars_swoop_precmd), so this
# no longer shells out to git a second time.
_lcars_git_seg() {
  local branch=$1
  [[ -z $branch ]] && return
  local ind=""
  (( $2 )) && ind+='+'; (( $3 )) && ind+='!'; (( $4 )) && ind+='?'
  print -rn -- "${branch}${ind:+ $ind}"
}

# ---- render one bar row of COLOR chips (text row) or blanks (other row) -----
# args: alternating "text" "color" ... ; $LC_ROWMODE = text|blank
# Chips ride on a 1-col black gap on either side; adjacent chips share (comb) a
# single gap column, so N chips draw N+1 gaps. Width bookkeeping must match: see
# `gapw` in the precmd fill calc.
_lcars_chips() {
  local i
  (( $# > 0 )) && { _lc_blk; _lc_sp 1; }                  # leading gap
  for (( i=1; i<=$#; i+=2 )); do
    _lc_bg "${@[i+1]}"
    if [[ $LC_ROWMODE == text ]]; then _lc_fg '0;0;0'; print -n -- "${@[i]}"; else _lc_sp "${#${@[i]}}"; fi
    _lc_blk; _lc_sp 1                                      # trailing gap (combs with next chip's leading)
  done
}

# ---- preexec ---------------------------------------------------------------
# Render-only. _LCARS_CMD_RAN and the closing OSC 133;C belong to the data
# layer's _lcars_data_preexec, which lcars_prompt_data_install registers to run
# immediately after this — C has to be last so it ends the suppression window
# that keeps the STARDATE line below out of the command's captured output.
_lcars_swoop_preexec() {
  _LCARS_START=$EPOCHREALTIME
  if _lcars_graphics_ok; then
    # start line: [sky LED] STARDATE <astronomical Julian Day Number>  <UTC datetime>
    local -i jdn=$(( EPOCHSECONDS / 86400 + 2440588 ))
    local dt; TZ=UTC strftime -s dt '0%Y-%m-%dT%H:%M:%Sz' $EPOCHSECONDS
    printf '\e[48;2;%sm \e[0m \e[38;2;%smSTARDATE %d  %s\e[0m\n' "$_LC_PERI" "$_LC_DIM" "$jdn" "$dt"
  fi
}

# ---- precmd ----------------------------------------------------------------
_lcars_swoop_precmd() {
  # The data layer already ran (_lcars_data_precmd_open): it emitted OSC 133;D,
  # gathered this prompt's state into the _LCARS_S_* globals, and snapshotted
  # the "a command actually ran" flag into _LCARS_S_CMD_RAN. Everything below is
  # rendering. The closing half (133;A, chips, OSC 7, 133;B) runs after this
  # function returns — see lcars_prompt_data_install for why the order matters.
  local last_exit=$_LCARS_S_EXIT

  # Re-probe cell size after a WINCH (font zoom / display change / SIGWINCH). If it
  # changed, _lcars_probe_cell_size clears _LCARS_IMAGES_SENT so _lcars_transmit_images
  # sends the fresh set. _lcars_ensure_assets is cheap when the PNGs already exist.
  if [[ -n $_LCARS_CELL_DIRTY ]]; then
    _lcars_probe_cell_size
    _lcars_ensure_assets
    _LCARS_CELL_DIRTY=
  fi

  # ---- segment values, from the shared data layer --------------------------
  # Read, not recomputed: the data layer gathered these once so the swoop bar and
  # the OSC 7447 payload are built from one set of values and neither path pays
  # for a second round of git subprocesses.
  # (note: `status` is a read-only special in zsh -> use `estat`)
  local venv=$_LCARS_S_VENV py=$_LCARS_S_PY gbranch=$_LCARS_S_BRANCH cwd=$_LCARS_S_CWD
  local estat="" aws=""
  local -a gc; gc=("${_LCARS_S_GC[@]}")
  (( last_exit != 0 )) && estat="$last_exit"
  # The bar pads its own aws label; the wire form carries no padding.
  [[ -n $_LCARS_S_AWS ]] && aws=" AWS|${_LCARS_S_AWS} "

  if ! _lcars_graphics_ok; then
    local gi; gi=$(_lcars_git_seg "$gbranch" $gc[1] $gc[2] $gc[3])
    local aw=""
    if [[ -n $_LCARS_S_AWS ]]; then
      local aw_color="#ff9933"; [[ $_LCARS_S_AWS == dep ]] && aw_color="#ff3300"
      aw="%F{${aw_color}}AWS|${_LCARS_S_AWS}%f "
    fi
    PROMPT="%F{#5599ff}%~%f ${gi:+%F{#ffcc66}$gi%f }${aw}"$'\n'"%K{#9999ff} %k "
    PROMPT2="%K{#9999ff} %k "
    # No OSC here: _lcars_data_precmd_close emits 133;A, the chips, OSC 7 and
    # 133;B after this function returns, on this path exactly as on the
    # graphics one. That is the point of the split — the data feed is not
    # gated on _lcars_graphics_ok and cannot be broken by a change to either
    # render path.
    return
  fi

  # Pick each end's image. Default (split-swoop disabled): always a left elbow + a right cap.
  # An elbow (rounded corner + stem) bakes its own bar (lead 0); a cap gets `lead` orange bar
  # cols between the flat bar and the round end. The two bar rows are drawn as placeholder
  # cells (grid rows 0-1); the left elbow's 3rd grid row (stem stub + inner fillet) is drawn
  # on the input line via PROMPT (below) so it reflows too.
  local -i left_elbow=1 right_elbow=0
  if [[ -n $_LCARS_SPLIT_SWOOP ]]; then
    # Split-swoop ON: an elbow goes on every side that abuts another pane, so adjacent panes'
    # elbows meet at the divider (a double swoop over the orange border); the outer,
    # non-abutting side gets a round cap. A solo pane falls back to $_LCARS_STEM_SIDE.
    if [[ -z $_LCARS_PANE_CHECKED || -n $_LCARS_PANE_DIRTY ]]; then
      _lcars_detect_pane; _LCARS_PANE_CHECKED=1; _LCARS_PANE_DIRTY=   # refresh on 1st prompt + WINCH
    fi
    left_elbow=0 right_elbow=0
    if [[ -n $_LCARS_HAS_LEFT || -n $_LCARS_HAS_RIGHT ]]; then
      [[ -n $_LCARS_HAS_LEFT  ]] && left_elbow=1
      [[ -n $_LCARS_HAS_RIGHT ]] && right_elbow=1
    else
      [[ $_LCARS_STEM_SIDE == right ]] && right_elbow=1 || left_elbow=1
    fi
  fi

  local -i left_id right_id left_w right_w left_lead right_lead
  if (( left_elbow )); then left_id=1; left_w=$_LCARS_ELBOW; left_lead=0
  else                      left_id=3; left_w=$_LCARS_CAP;   left_lead=2; fi
  if (( right_elbow )); then right_id=2; right_w=$_LCARS_ELBOW; right_lead=0
  else                       right_id=4; right_w=$_LCARS_CAP;   right_lead=2; fi

  # 1) Close the previous command with an end-timestamp line (no bottom bar).
  #    [LED: green ok / red fail] <UTC datetime>  <duration if over threshold>
  if [[ -n $_LCARS_S_CMD_RAN ]]; then
    local -i dur=0; (( dur = (EPOCHREALTIME - ${_LCARS_START:-$EPOCHREALTIME}) * 1000 ))
    local d=""; (( dur > ${CMD_DURATION_THRESHOLD:-2000} )) && d="  ${dur}ms"
    local led=$_LC_OK; (( last_exit != 0 )) && led=$_LC_RED
    local dt; TZ=UTC strftime -s dt '0%Y-%m-%dT%H:%M:%Sz' $EPOCHSECONDS
    printf '\e[48;2;%sm \e[0m \e[38;2;%sm%s%s\e[0m\n' "$led" "$_LC_DIM" "$dt" "$d"
  fi

  # 2) Build chip groups (label text incl. padding, color).
  # Groups are assembled separately so they can be dropped in priority order when the
  # bar is too narrow. Drop order (lowest priority first): aws, py, git-state, venv, branch.
  # The error chip is never dropped.
  local -a chips_err chips_venv chips_py chips_aws chips_branch chips_state
  [[ -n $estat ]] && chips_err=(" $estat " "$_LC_RED")
  [[ -n $venv   ]] && chips_venv=(" $venv "   "$_LC_LIL")
  [[ -n $py     ]] && chips_py=(" $py "     "$_LC_PERI")
  if [[ -n $aws ]]; then
    local aws_color=$_LC_AWS
    [[ $_LCARS_S_AWS == dep ]] && aws_color=$_LC_RED
    chips_aws+=("$aws" "$aws_color")
  fi
  if [[ -n $gbranch ]]; then
    chips_branch=(" $gbranch " "$_LC_GOLD")
    (( gc[1] )) && chips_state+=(" $(printf '%02d-%s' $gc[1] $_LC_GIT_STAGED) "    "$_LC_GOLD")
    (( gc[2] )) && chips_state+=(" $(printf '%02d-%s' $gc[2] $_LC_GIT_MODIFIED) "  "$_LC_GOLD")
    (( gc[3] )) && chips_state+=(" $(printf '%02d-%s' $gc[3] $_LC_GIT_UNTRACKED) " "$_LC_GOLD")
  fi

  local ptxt=" $cwd "
  local -i mid=$(( COLUMNS - left_w - right_w ))       # cells between the two end images

  # _lcars_row_fits: return 0 (true) if the given chips array + ptxt fits in mid cols.
  _lcars_row_fits() {
    local -a _chips=("${@}")
    local -i _cw=0 _i _n=$(( $#_chips / 2 ))
    for (( _i=1; _i<=$#_chips; _i+=2 )); do (( _cw += ${#_chips[_i]} )); done
    local -i _gw=0; (( _n > 0 )) && _gw=$(( _n + 1 ))
    local -i _am=$(( 1 + (_n > 0) + ${#ptxt} + right_lead ))
    return $(( (mid - left_lead - _cw - _gw - _am) < 0 ))
  }

  # Assemble all groups; iteratively drop lowest-priority groups until the row fits.
  local -a chips
  chips=("${chips_err[@]}" "${chips_venv[@]}" "${chips_py[@]}" "${chips_aws[@]}"
         "${chips_branch[@]}" "${chips_state[@]}")
  if ! _lcars_row_fits "${chips[@]}"; then
    chips=("${chips_err[@]}" "${chips_venv[@]}" "${chips_py[@]}"
           "${chips_branch[@]}" "${chips_state[@]}")           # drop aws
    if ! _lcars_row_fits "${chips[@]}"; then
      chips=("${chips_err[@]}" "${chips_venv[@]}"
             "${chips_branch[@]}" "${chips_state[@]}")         # drop aws + py
      if ! _lcars_row_fits "${chips[@]}"; then
        chips=("${chips_err[@]}" "${chips_venv[@]}" "${chips_branch[@]}")  # drop aws + py + state
        if ! _lcars_row_fits "${chips[@]}"; then
          chips=("${chips_err[@]}" "${chips_branch[@]}")       # drop aws + py + state + venv
          if ! _lcars_row_fits "${chips[@]}"; then
            chips=("${chips_err[@]}")                          # drop all except error
          fi
        fi
      fi
    fi
  fi
  unfunction _lcars_row_fits

  # If still too narrow even with no chips, shorten the path label chip.
  local -i mid_floor=$(( mid - left_lead - right_lead - 1 ))  # cols available for ptxt (when chipless: 1 black gap)
  if (( $#chips == 0 && mid_floor < ${#ptxt} )); then
    if (( mid_floor >= 5 )); then
      ptxt=" ${${ptxt[2,-2]}:0:$(( mid_floor - 2 ))} "
    else
      ptxt=" ~ "   # absolute minimum; bar degrades to elbow + fill + cap
    fi
  fi

  local -i chipsw=0 i
  for (( i=1; i<=$#chips; i+=2 )); do (( chipsw += ${#chips[i]} )); done
  local -i nchips=$(( $#chips / 2 ))
  local -i gapw=0; (( nchips > 0 )) && gapw=$(( nchips + 1 ))   # N+1 combed gap cols
  # A label chip is held off the chip beside it by TWO columns — [1 black][1 bar] — of
  # which only the one nearer that chip is explicitly black (docs/lcars-design.md, "chip").
  # With no chip beside it there is nothing to be held off: just the 1-col black gap, the
  # bar fill already reads as the separation. Matches dashboard/segments.py chip_bar_before.
  local -i labsep_bar=$(( nchips > 0 ))
  local -i amotif=$(( 1 + labsep_bar + ${#ptxt} + right_lead ))  # black gap + bar col + label chip + pre-cap buffer
  local -i fill=$(( mid - left_lead - chipsw - gapw - amotif )); (( fill < 0 )) && fill=0

  # 3) Top swoop bar as two chrome lines. The curved ends are Unicode placeholders (real
  # text cells), so each row scrolls and reflows with its bar on a pane resize instead of
  # leaving a pinned, dangling elbow/cap in scrollback. Printing the rows with trailing
  # newlines lets the terminal scroll them naturally (no reserve/relative-cursor dance).
  _lcars_transmit_images
  # The bar-abutting edge is the LAST col of the left end; pass it as flat-col so its cell
  # blends into the bar (no 1px seam). See _lc_ph. The right cap's left edge (col 0) is fully
  # opaque at all rows so no seam fix is needed there — cap cells get black bg (default, -1)
  # so the arc's transparent corners show the terminal void, making the round shape visible.
  local -i lflat=$(( left_w - 1 )) rflat=-1
  # bar row 0 (top): [left end] [left lead] blank chips + fill + blank label chip + [right lead] [right end]
  # The label chip spans the full height of the bar, so this row is black across its width too.
  _lc_ph "$left_id" 0 "$left_w" "$lflat"; _lc_bg "$_LC_O"; _lc_sp "$left_lead"
  LC_ROWMODE=blank _lcars_chips "${chips[@]}"
  _lc_bg "$_LC_O"; _lc_sp "$fill"
  _lc_blk; _lc_sp 1
  (( labsep_bar )) && { _lc_bg "$_LC_O"; _lc_sp 1 }
  _lc_blk; _lc_sp "${#ptxt}"
  _lc_bg "$_LC_O"; _lc_sp "$right_lead"; _lc_rst
  _lc_ph "$right_id" 0 "$right_w" "$rflat"; print
  # bar row 1 (bottom): [left end] [left lead] color chips + fill + path label chip + [right lead] [right end]
  # The label chip is the bar's accent as TEXT on black; ptxt carries its 1-col black padding.
  _lc_ph "$left_id" 1 "$left_w" "$lflat"; _lc_bg "$_LC_O"; _lc_sp "$left_lead"
  LC_ROWMODE=text _lcars_chips "${chips[@]}"
  _lc_bg "$_LC_O"; _lc_sp "$fill"
  _lc_blk; _lc_sp 1
  (( labsep_bar )) && { _lc_bg "$_LC_O"; _lc_sp 1 }
  _lc_blk; _lc_fg "$_LC_O"; print -n -- "$ptxt"
  _lc_bg "$_LC_O"; _lc_sp "$right_lead"; _lc_rst
  _lc_ph "$right_id" 1 "$right_w" "$rflat"; print

  # Input line (elbow grid row 2). The stem stub + inner fillet ARE the elbow image's third
  # row, so drawing them as the real placeholder cells (grid row 2, cols 0-2) makes the stem
  # a pixel-exact continuation of the bar above — same image, so no seam and the fillet is
  # kept. Three cells, not two: the fillet's tail runs into col 2 (stem width + fillet radius
  # is more than two cells at every cell size), so with two the tail was cut at the cell
  # boundary and the cursor, starting there, touched it (lcarcat-5qq). zsh counts each
  # placeholder cell as 1 display column (verified), so PROMPT stays width-correct with the
  # editable area at col 4 (1-based); the ESC runs are %{…%}-wrapped as zero width.
  # PROMPT2 continues the stem below as a plain periwinkle bg cell (no fillet), which lines
  # up under the image stem at col 1, then pads to the same width. A cap on the left has no
  # stem → both plain.
  if (( left_elbow )); then
    local E=$'\e'
    local _s0="${_LC_PH}${_LC_RD[3]}${_LC_RD[1]}"   # grid row 2, col 0: stem
    local _s1="${_LC_PH}${_LC_RD[3]}${_LC_RD[2]}"   # grid row 2, col 1: inner fillet
    local _s2="${_LC_PH}${_LC_RD[3]}${_LC_RD[3]}"   # grid row 2, col 2: fillet tail
    PROMPT="%{${E}[48;2;0;0;0m${E}[38;5;${left_id}m%}${_s0}${_s1}${_s2}%{${E}[0m%}"
    PROMPT2="%K{#9999ff} %k  "
  else
    PROMPT="  "; PROMPT2="  "
  fi

  # 133;A, the chip payload, OSC 7 and 133;B follow, emitted by
  # _lcars_data_precmd_close once this function returns — after the swoop bar
  # has streamed out with no block open, so the bar is never captured as a
  # command's output, and with B last so it suppresses the elbow-stem PROMPT
  # bytes the same way it suppresses echoed input until preexec's 133;C.
}

# ---- toggle ----------------------------------------------------------------
_lcars_prompt_enable() {
  add-zsh-hook -d precmd  print_prompt_timestamp
  add-zsh-hook -d preexec print_command_timestamp
  add-zsh-hook -d preexec track_command_start
  unfunction precmd 2>/dev/null
  # The data layer installs its own hooks with the render hooks interleaved at
  # the one point they belong: precmd becomes [data_open, render, data_close]
  # and preexec [render, data_C]. Stating the order there, as an argument list,
  # is why neither file has to reason about precmd_functions array indices.
  lcars_prompt_data_install _lcars_swoop_precmd _lcars_swoop_preexec
  _LCARS_PROMPT_ON=1
  # Probe kitty's actual cell.width/height first so we transmit correctly-sized PNGs.
  # Any mismatch produces a 1-2 device-px aspect-fit inset in the elbow stem.
  _lcars_probe_cell_size
  _lcars_ensure_assets
  # Transmit images immediately so they are registered before the first precmd fires.
  # If transmission and placeholder rendering happen in the same output flush, kitty
  # may not have processed the image before drawing the placeholders, causing the first
  # prompt's elbow to appear shifted. Transmitting here (at enable time, before any
  # precmd) ensures the image is ready when the first bar is drawn.
  _LCARS_IMAGES_SENT=
  _lcars_transmit_images
  # Arm pane detection for the first prompt (only consulted when split-swoop is enabled)
  # and clear the cell-size dirty flag so precmd doesn't reprobe on the very first draw.
  _LCARS_PANE_CHECKED=; _LCARS_PANE_DIRTY=1
  _LCARS_CELL_DIRTY=
  if zle; then zle reset-prompt; fi
  return 0
}
_lcars_prompt_disable() {
  # Drops the data hooks too. Turning the LCARS prompt off means turning off the
  # feed it drives — a plain prompt has no block boundaries to report.
  lcars_prompt_data_uninstall
  _LCARS_PROMPT_ON=
  source ~/.config/zsh/prompt.zsh
  if zle; then zle reset-prompt; fi
  return 0
}
lcarsprompt() {
  case "${1:-toggle}" in
    on)  _lcars_prompt_enable ;;
    off) _lcars_prompt_disable ;;
    *)   [[ -n $_LCARS_PROMPT_ON ]] && _lcars_prompt_disable || _lcars_prompt_enable ;;
  esac
}
