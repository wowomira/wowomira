/**
 * 锦鲤游墨池 · 物理骨骼互动引擎 (Song-Dynasty Gongbi Interactive Koi Pond)
 *
 * Features:
 * - 14-segment real-time Spine IK + 18-strip textured mesh deformation of Gongbi koi art
 * - 3 lively koi with distinct personalities (vermilion, gilded, darting young koi)
 * - Mouse interactions:
 *     1. Gentle hover / slow move -> curious koi swim over and orbit near cursor
 *     2. Fast cursor sweep        -> startled darting burst + rapid tail flick + bubbles
 *     3. Click on pond water      -> drop floating tea-crumb fish food; koi race to eat
 *     4. Water ripples            -> soft Song ink / night moonlight concentric rings
 * - Dual theme (light / dark) + live contribution calendar data (zero hardcoding)
 * - Zero external dependencies, works under both HTTP and local file:// preview
 */
(function (global) {
  "use strict";

  const W = 880;
  const H = 250;
  const POND = { x: 22, y: 54, w: 836, h: 156 };
  const ZH_MONTHS = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "腊月"];

  const THEMES = {
    light: {
      surface: "#F5F0E4",
      surfaceEnd: "#ECE4D2",
      surfaceElevated: "#FFFDF9",
      border: "rgba(28,30,29,0.22)",
      borderStrong: "rgba(22,93,79,0.44)",
      highlight: "rgba(255,255,255,0.88)",
      shadow: "rgba(28,30,29,0.10)",
      text: "#151817",
      muted: "#484D4A",
      subtle: "#6C726E",
      accent: "#165D4F",
      seal: "#C83224",
      sealFg: "#FFF9F2",
      corner: "rgba(150,46,36,0.40)",
      pondBorder: "rgba(22,93,79,0.44)",
      ripple: "rgba(22,93,79,0.46)",
      bubble: "rgba(255,255,255,0.78)",
      foodFill: "#D45536",
      foodGlow: "rgba(200,50,36,0.28)",
      veil: "rgba(245,240,228,0.32)",
      levels: ["#DCE6E1", "#A8CFC3", "#64A896", "#237362", "#124B3F"],
      zeroAlpha: 0.32,
      zeroStroke: "rgba(22,93,79,0.14)",
      bgImg: "../assets/embed/pond-bg-light.jpg",
    },
    dark: {
      surface: "#151D26",
      surfaceEnd: "#101720",
      surfaceElevated: "#1F2B38",
      border: "rgba(170,204,234,0.22)",
      borderStrong: "rgba(116,184,234,0.46)",
      highlight: "rgba(216,236,255,0.14)",
      shadow: "rgba(0,0,0,0.48)",
      text: "#EFF5FA",
      muted: "#B3C3D4",
      subtle: "#8497AB",
      accent: "#6BB6E8",
      seal: "#E7C27D",
      sealFg: "#141D26",
      corner: "rgba(231,194,125,0.46)",
      pondBorder: "rgba(116,184,234,0.42)",
      ripple: "rgba(140,198,242,0.48)",
      bubble: "rgba(200,232,255,0.72)",
      foodFill: "#F2C166",
      foodGlow: "rgba(242,193,102,0.34)",
      veil: "rgba(21,29,38,0.36)",
      levels: ["#1A2736", "#1D4A68", "#2B749E", "#4AA3D4", "#E7C27D"],
      zeroAlpha: 0.38,
      zeroStroke: "rgba(138,178,218,0.12)",
      bgImg: "../assets/embed/pond-bg-dark.jpg",
    },
  };

  function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function normAngle(a) {
    while (a > Math.PI) a -= Math.PI * 2;
    while (a < -Math.PI) a += Math.PI * 2;
    return a;
  }

  function roundRectPath(ctx, x, y, w, h, r) {
    const rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.arcTo(x + w, y, x + w, y + h, rr);
    ctx.arcTo(x + w, y + h, x, y + h, rr);
    ctx.arcTo(x, y + h, x, y, rr);
    ctx.arcTo(x, y, x + w, y, rr);
    ctx.closePath();
  }

  function loadImage(src) {
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = src;
    });
  }

  function buildFallbackCalendar() {
    const weeks = [];
    const now = new Date();
    const start = new Date(now.getTime() - 364 * 86400000);
    let curWeek = new Array(7).fill(null);
    let active = 0;
    for (let i = 0; i < 365; i++) {
      const d = new Date(start.getTime() + i * 86400000);
      const dow = d.getDay();
      if (dow === 0 && i > 0) {
        weeks.push(curWeek);
        curWeek = new Array(7).fill(null);
      }
      const w = Math.floor(i / 7);
      const wave = Math.sin(w * 0.28 + dow * 0.45) + 0.6 * Math.cos(w * 0.13 - dow * 0.3);
      let lvl = 0;
      if (wave > 0.95) lvl = 4;
      else if (wave > 0.55) lvl = 3;
      else if (wave > 0.18) lvl = 2;
      else if (wave > -0.15 && i % 3 === 0) lvl = 1;
      if (lvl > 0) active++;
      const iso = d.toISOString().slice(0, 10);
      curWeek[dow] = { date: iso, level: lvl, count: lvl };
    }
    weeks.push(curWeek);
    return { total: active * 2, active_days: active, longest_streak: 4, weeks: weeks.slice(-53) };
  }

  class SpineKoi {
    constructor(opts) {
      this.spriteKey = opts.spriteKey;
      this.length = opts.length;
      this.width = opts.length * (69 / 168);
      this.baseSpeed = opts.baseSpeed;
      this.maxSpeed = opts.maxSpeed;
      this.turnRate = opts.turnRate;
      this.curiosity = opts.curiosity;
      this.segments = 14;
      this.segLen = this.length / (this.segments - 1);

      this.x = opts.x;
      this.y = opts.y;
      this.angle = opts.angle;
      this.speed = this.baseSpeed;
      this.targetSpeed = this.baseSpeed;
      this.phase = opts.phase || Math.random() * Math.PI * 2;
      this.wanderAngle = opts.angle;
      this.wanderTimer = 1.0 + Math.random() * 2.0;
      this.scareTimer = 0;
      this.dartTimer = 0;
      this.bubbleTimer = 0;

      this.spine = [];
      for (let i = 0; i < this.segments; i++) {
        this.spine.push({
          x: this.x - Math.cos(this.angle) * i * this.segLen,
          y: this.y - Math.sin(this.angle) * i * this.segLen,
          angle: this.angle,
        });
      }
    }

    update(dt, mouse, foods, onEat, spawnRipple, spawnBubble) {
      const marginX = 52;
      const marginY = 26;
      const left = POND.x + marginX;
      const right = POND.x + POND.w - marginX;
      const top = POND.y + marginY + 12;
      const bottom = POND.y + POND.h - marginY;

      this.wanderTimer -= dt;
      if (this.scareTimer > 0) this.scareTimer -= dt;
      if (this.dartTimer > 0) this.dartTimer -= dt;

      let desiredAngle = this.wanderAngle;
      let priority = 0; // 0 wander, 1 mouse curious, 2 food, 3 startled

      // 1. Check startled reaction to fast cursor sweep
      if (mouse.inside && mouse.speed > 420) {
        const dx = this.x - mouse.x;
        const dy = this.y - mouse.y;
        const dist = Math.hypot(dx, dy);
        if (dist < 135) {
          this.scareTimer = 1.05;
          desiredAngle = Math.atan2(dy, dx) + (Math.random() - 0.5) * 0.35;
          this.targetSpeed = this.maxSpeed * 1.18;
          priority = 3;
          if (Math.random() < 0.45) {
            spawnBubble(this.spine[this.segments - 2].x, this.spine[this.segments - 2].y);
          }
        }
      }

      // 2. Race toward nearest floating food crumb
      if (priority < 3 && foods.length > 0) {
        let bestFood = null;
        let bestDist = 360;
        for (let i = 0; i < foods.length; i++) {
          const f = foods[i];
          const d = Math.hypot(f.x - this.x, f.y - this.y);
          if (d < bestDist) {
            bestDist = d;
            bestFood = f;
          }
        }
        if (bestFood) {
          desiredAngle = Math.atan2(bestFood.y - this.y, bestFood.x - this.x);
          this.targetSpeed = clamp(this.baseSpeed * 1.65 + bestDist * 0.25, this.baseSpeed * 1.35, this.maxSpeed);
          priority = 2;
          if (bestDist < 18) {
            onEat(bestFood, this);
          }
        }
      }

      // 3. Curious approach & playful orbit around gentle cursor
      if (priority === 0 && this.scareTimer <= 0 && mouse.inside) {
        const dx = mouse.x - this.x;
        const dy = mouse.y - this.y;
        const dist = Math.hypot(dx, dy);
        if (dist < 220) {
          const toCursor = Math.atan2(dy, dx);
          if (dist > 54) {
            desiredAngle = toCursor;
            this.targetSpeed = this.baseSpeed * (1.05 + 0.35 * this.curiosity);
          } else {
            // Orbit gracefully around the fingertip
            desiredAngle = toCursor + Math.PI * 0.48;
            this.targetSpeed = this.baseSpeed * 0.92;
          }
          priority = 1;
        }
      }

      // 4. Organic dart-and-glide wandering
      if (priority === 0) {
        if (this.wanderTimer <= 0) {
          this.wanderTimer = 1.4 + Math.random() * 2.4;
          this.wanderAngle = this.angle + (Math.random() - 0.5) * 1.45;
          if (Math.random() < 0.34) {
            // Playful quick dart
            this.dartTimer = 0.65;
            this.targetSpeed = this.baseSpeed * 1.55;
            spawnRipple(this.spine[this.segments - 1].x, this.spine[this.segments - 1].y, 0.55);
          } else {
            this.targetSpeed = this.baseSpeed * (0.78 + Math.random() * 0.34);
          }
        }
        desiredAngle = this.wanderAngle;
        if (this.scareTimer <= 0 && this.dartTimer <= 0) {
          this.targetSpeed += (this.baseSpeed - this.targetSpeed) * Math.min(1, dt * 1.5);
        }
      }

      // Soft pond wall avoidance steering
      let steerX = Math.cos(desiredAngle);
      let steerY = Math.sin(desiredAngle);
      if (this.x < left) steerX += ((left - this.x) / 48) * 2.2;
      if (this.x > right) steerX -= ((this.x - right) / 48) * 2.2;
      if (this.y < top) steerY += ((top - this.y) / 36) * 2.4;
      if (this.y > bottom) steerY -= ((this.y - bottom) / 36) * 2.4;
      const finalDesired = Math.atan2(steerY, steerX);

      // Smooth angular turn + speed easing
      const diff = normAngle(finalDesired - this.angle);
      const maxTurn = this.turnRate * (priority >= 2 ? 1.55 : 1.0) * dt;
      this.angle = normAngle(this.angle + clamp(diff, -maxTurn, maxTurn));
      this.speed += (this.targetSpeed - this.speed) * Math.min(1, dt * 5.2);

      // Move head forward
      this.x += Math.cos(this.angle) * this.speed * dt;
      this.y += Math.sin(this.angle) * this.speed * dt;
      this.x = clamp(this.x, POND.x + 18, POND.x + POND.w - 18);
      this.y = clamp(this.y, POND.y + 22, POND.y + POND.h - 14);

      // Advance tail-wave phase proportionally to swimming speed
      const swimFreq = 5.4 + (this.speed / this.baseSpeed) * 4.4;
      this.phase += dt * swimFreq;

      // Trailing bubbles during brisk swimming
      this.bubbleTimer -= dt;
      if (this.speed > this.baseSpeed * 1.25 && this.bubbleTimer <= 0) {
        this.bubbleTimer = 0.16 + Math.random() * 0.14;
        const tail = this.spine[this.segments - 2];
        spawnBubble(tail.x, tail.y);
      }

      // Update 14-segment IK spine chain (head at index 0, veil tail at index 13)
      this.spine[0].x = this.x;
      this.spine[0].y = this.y;
      this.spine[0].angle = this.angle;

      const waveAmp = 0.055 + clamp(this.speed / this.maxSpeed, 0.3, 1.3) * 0.085;
      for (let i = 1; i < this.segments; i++) {
        const prev = this.spine[i - 1];
        const cur = this.spine[i];
        const dx = cur.x - prev.x;
        const dy = cur.y - prev.y;
        let segAng = Math.atan2(dy, dx);
        // Add progressive sinusoidal swimming undulation toward tail
        const t = i / (this.segments - 1);
        const undulate = Math.sin(this.phase - i * 0.56) * waveAmp * (t * t * 1.45 + 0.15);
        // Constrain max bend per joint so fish body stays organically smooth
        const backRef = normAngle(prev.angle + Math.PI);
        const rel = clamp(normAngle(segAng - backRef), -0.34, 0.34);
        segAng = backRef + rel + undulate;

        cur.x = prev.x + Math.cos(segAng) * this.segLen;
        cur.y = prev.y + Math.sin(segAng) * this.segLen;
        cur.angle = normAngle(segAng + Math.PI);
      }
    }

    draw(ctx, sprite, isDark) {
      if (!sprite) return;
      const sw = sprite.naturalWidth || 168;
      const sh = sprite.naturalHeight || 69;

      // 1. Curved soft underwater shadow following the spine
      ctx.save();
      ctx.beginPath();
      for (let i = 0; i < this.segments; i++) {
        const p = this.spine[i];
        const sx = p.x + 2.5;
        const sy = p.y + 6.5;
        if (i === 0) ctx.moveTo(sx, sy);
        else ctx.lineTo(sx, sy);
      }
      ctx.strokeStyle = isDark ? "rgba(0,0,0,0.34)" : "rgba(18,46,40,0.16)";
      ctx.lineWidth = this.width * 0.34;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.stroke();
      ctx.restore();

      // 2. Render 18 overlapping vertical texture strips along the 14-segment curved spine
      // Sprite head is at u=1 (x=sw), veil tail is at u=0 (x=0)
      const strips = 18;
      const overlap = 1.65;
      for (let s = strips - 1; s >= 0; s--) {
        const uCenter = (s + 0.5) / strips; // 0 = tail tip, 1 = snout
        const spinePos = (1 - uCenter) * (this.segments - 1);
        const i0 = Math.floor(spinePos);
        const i1 = Math.min(this.segments - 1, i0 + 1);
        const frac = spinePos - i0;
        const p0 = this.spine[i0];
        const p1 = this.spine[i1];
        const px = p0.x + (p1.x - p0.x) * frac;
        const py = p0.y + (p1.y - p0.y) * frac;
        const ang = p0.angle + normAngle(p1.angle - p0.angle) * frac;

        const srcX = (s / strips) * sw;
        const srcW = Math.min(sw - srcX, (sw / strips) * overlap);
        const dstW = (this.length / strips) * overlap;
        const dstH = this.width;

        ctx.save();
        ctx.translate(px, py);
        ctx.rotate(ang);
        ctx.drawImage(sprite, srcX, 0, srcW, sh, -dstW * 0.5, -dstH * 0.5, dstW, dstH);
        ctx.restore();
      }
    }
  }

  class InteractiveKoiPond {
    constructor(canvas, opts) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.themeName = opts.theme || "light";
      this.dataUrl = opts.dataUrl || "../assets/generated/koi-pond-data.json";
      this.meta = {
        title: "锦鲤游墨池",
        subtitle: "近一年笔耕热度 · 三鲤戏墨",
        poetic_note: "鱼戏青冥 · 笔耕不辍",
        seal_chars: "鱼乐",
      };
      this.calendar = buildFallbackCalendar();
      this.sprites = { main: null, sub: null };
      this.bgImages = { light: null, dark: null };
      this.ripples = [];
      this.bubbles = [];
      this.foods = [];
      this.mouse = { x: -999, y: -999, prevX: -999, prevY: -999, speed: 0, inside: false, lastRippleX: -999, lastRippleY: -999 };
      this.lastTime = 0;
      this.ambientRippleTimer = 1.2;
      this.rafId = null;

      this.kois = [
        new SpineKoi({ spriteKey: "main", length: 92, baseSpeed: 64, maxSpeed: 175, turnRate: 2.9, curiosity: 1.0, x: POND.x + 220, y: POND.y + 82, angle: 0.15 }),
        new SpineKoi({ spriteKey: "sub", length: 74, baseSpeed: 58, maxSpeed: 165, turnRate: 3.3, curiosity: 0.85, x: POND.x + 610, y: POND.y + 104, angle: Math.PI - 0.2 }),
        new SpineKoi({ spriteKey: "main", length: 52, baseSpeed: 76, maxSpeed: 205, turnRate: 4.1, curiosity: 1.15, x: POND.x + 410, y: POND.y + 68, angle: -0.4 }),
      ];

      this._setupDPR();
      this._bindEvents();
      this._loadAssets();
      this.start();
    }

    _setupDPR() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.dpr = dpr;
      this.canvas.width = Math.round(W * dpr);
      this.canvas.height = Math.round(H * dpr);
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    async _loadAssets() {
      const [mainSpr, subSpr, bgL, bgD] = await Promise.all([
        loadImage("../assets/embed/koi-vermilion.png"),
        loadImage("../assets/embed/koi-gilded.png"),
        loadImage(THEMES.light.bgImg),
        loadImage(THEMES.dark.bgImg),
      ]);
      this.sprites.main = mainSpr;
      this.sprites.sub = subSpr;
      this.bgImages.light = bgL;
      this.bgImages.dark = bgD;

      if (global.__KOI_POND_DATA__ && global.__KOI_POND_DATA__.calendar) {
        const payload = global.__KOI_POND_DATA__;
        this.calendar = payload.calendar;
        if (payload.title) this.meta.title = payload.title;
        if (payload.subtitle) this.meta.subtitle = payload.subtitle;
        if (payload.poetic_note) this.meta.poetic_note = payload.poetic_note;
        if (payload.seal_chars) this.meta.seal_chars = payload.seal_chars;
      } else {
        try {
          const res = await fetch(this.dataUrl);
          if (res.ok) {
            const payload = await res.json();
            if (payload.calendar && Array.isArray(payload.calendar.weeks)) {
              this.calendar = payload.calendar;
            }
            if (payload.title) this.meta.title = payload.title;
            if (payload.subtitle) this.meta.subtitle = payload.subtitle;
            if (payload.poetic_note) this.meta.poetic_note = payload.poetic_note;
            if (payload.seal_chars) this.meta.seal_chars = payload.seal_chars;
          }
        } catch (_) {
          // Fallback deterministic calendar already active
        }
      }
    }

    setTheme(mode) {
      this.themeName = mode === "dark" ? "dark" : "light";
    }

    _canvasPos(e) {
      const rect = this.canvas.getBoundingClientRect();
      return {
        x: ((e.clientX - rect.left) / rect.width) * W,
        y: ((e.clientY - rect.top) / rect.height) * H,
      };
    }

    _inPond(x, y) {
      return x >= POND.x && x <= POND.x + POND.w && y >= POND.y && y <= POND.y + POND.h;
    }

    spawnRipple(x, y, strength = 1.0) {
      this.ripples.push({ x, y, r: 3.5, maxR: 22 + 18 * strength, alpha: 0.68 * strength, life: 0, dur: 1.45 + 0.45 * strength });
      if (this.ripples.length > 28) this.ripples.shift();
    }

    spawnBubble(x, y) {
      this.bubbles.push({
        x: x + (Math.random() - 0.5) * 6,
        y: y + (Math.random() - 0.5) * 6,
        r: 1.2 + Math.random() * 1.8,
        vx: (Math.random() - 0.5) * 14,
        vy: -8 - Math.random() * 12,
        life: 0,
        dur: 0.75 + Math.random() * 0.5,
      });
      if (this.bubbles.length > 36) this.bubbles.shift();
    }

    _bindEvents() {
      const onMove = (e) => {
        const pt = this._canvasPos(e);
        const inside = this._inPond(pt.x, pt.y);
        if (this.mouse.inside && inside) {
          const dist = Math.hypot(pt.x - this.mouse.prevX, pt.y - this.mouse.prevY);
          this.mouse.speed = this.mouse.speed * 0.55 + (dist * 60) * 0.45;
          if (Math.hypot(pt.x - this.mouse.lastRippleX, pt.y - this.mouse.lastRippleY) > 28) {
            this.spawnRipple(pt.x, pt.y, clamp(0.55 + this.mouse.speed / 900, 0.55, 1.15));
            this.mouse.lastRippleX = pt.x;
            this.mouse.lastRippleY = pt.y;
          }
        }
        this.mouse.prevX = pt.x;
        this.mouse.prevY = pt.y;
        this.mouse.x = pt.x;
        this.mouse.y = pt.y;
        this.mouse.inside = inside;
        this.canvas.style.cursor = inside ? "pointer" : "default";
      };

      const onLeave = () => {
        this.mouse.inside = false;
        this.mouse.speed = 0;
      };

      const onDown = (e) => {
        if (e.button !== 0) return;
        const pt = this._canvasPos(e);
        if (!this._inPond(pt.x, pt.y)) return;
        // Drop 3-4 tea-crumb fish food pellets
        this.spawnRipple(pt.x, pt.y, 1.25);
        this.spawnRipple(pt.x, pt.y, 0.72);
        const count = 3 + Math.floor(Math.random() * 2);
        for (let i = 0; i < count; i++) {
          const a = Math.random() * Math.PI * 2;
          const rad = 4 + Math.random() * 16;
          this.foods.push({
            x: clamp(pt.x + Math.cos(a) * rad, POND.x + 18, POND.x + POND.w - 18),
            y: clamp(pt.y + Math.sin(a) * rad, POND.y + 24, POND.y + POND.h - 14),
            r: 2.3 + Math.random() * 1.1,
            phase: Math.random() * Math.PI * 2,
            life: 0,
            maxLife: 18,
          });
        }
        if (this.foods.length > 24) this.foods.splice(0, this.foods.length - 24);
      };

      this.canvas.addEventListener("pointermove", onMove);
      this.canvas.addEventListener("pointerleave", onLeave);
      this.canvas.addEventListener("pointerdown", onDown);
      this.canvas.addEventListener("contextmenu", (e) => e.preventDefault());
      this.canvas.addEventListener("dragstart", (e) => e.preventDefault());
    }

    start() {
      const tick = (now) => {
        const dt = this.lastTime ? Math.min(0.05, (now - this.lastTime) / 1000) : 0.016;
        this.lastTime = now;
        this._update(dt);
        this._render();
        this.rafId = requestAnimationFrame(tick);
      };
      this.rafId = requestAnimationFrame(tick);
    }

    _update(dt) {
      this.mouse.speed *= Math.pow(0.06, dt);

      // Periodic calm ambient ripples
      this.ambientRippleTimer -= dt;
      if (this.ambientRippleTimer <= 0) {
        this.ambientRippleTimer = 2.1 + Math.random() * 1.8;
        this.spawnRipple(
          POND.x + 120 + Math.random() * (POND.w - 240),
          POND.y + 38 + Math.random() * (POND.h - 62),
          0.62
        );
      }

      // Update floating food pellets
      for (let i = this.foods.length - 1; i >= 0; i--) {
        const f = this.foods[i];
        f.life += dt;
        f.phase += dt * 3.2;
        if (f.life > f.maxLife) this.foods.splice(i, 1);
      }

      // Update koi physics & eat detection
      const eatenSet = new Set();
      const onEat = (food, koi) => {
        if (eatenSet.has(food)) return;
        eatenSet.add(food);
        this.spawnRipple(food.x, food.y, 1.05);
        for (let k = 0; k < 3; k++) this.spawnBubble(food.x, food.y);
        koi.dartTimer = 0.45;
      };

      for (let i = 0; i < this.kois.length; i++) {
        this.kois[i].update(
          dt,
          this.mouse,
          this.foods,
          onEat,
          (x, y, s) => this.spawnRipple(x, y, s),
          (x, y) => this.spawnBubble(x, y)
        );
      }
      if (eatenSet.size > 0) {
        this.foods = this.foods.filter((f) => !eatenSet.has(f));
      }

      // Update ripples & bubbles
      for (let i = this.ripples.length - 1; i >= 0; i--) {
        const rp = this.ripples[i];
        rp.life += dt;
        const p = rp.life / rp.dur;
        rp.r = 3.5 + (rp.maxR - 3.5) * (1 - Math.pow(1 - p, 2.2));
        if (p >= 1) this.ripples.splice(i, 1);
      }
      for (let i = this.bubbles.length - 1; i >= 0; i--) {
        const b = this.bubbles[i];
        b.life += dt;
        b.x += b.vx * dt;
        b.y += b.vy * dt;
        if (b.life >= b.dur) this.bubbles.splice(i, 1);
      }
    }

    _render() {
      const ctx = this.ctx;
      const th = THEMES[this.themeName];
      const isDark = this.themeName === "dark";
      ctx.clearRect(0, 0, W, H);

      // 1. Card outer shell matching svg_theme.py
      ctx.save();
      roundRectPath(ctx, 1, 2, W - 2, H - 2, 5);
      ctx.fillStyle = th.shadow;
      ctx.fill();

      const bgGrad = ctx.createLinearGradient(0, 0, W, H);
      bgGrad.addColorStop(0, th.surface);
      bgGrad.addColorStop(1, th.surfaceEnd);
      roundRectPath(ctx, 0.75, 0.75, W - 1.5, H - 2.25, 5);
      ctx.fillStyle = bgGrad;
      ctx.fill();
      ctx.strokeStyle = th.border;
      ctx.lineWidth = 1.2;
      ctx.stroke();

      // Top highlight + accent crest bar
      ctx.beginPath();
      ctx.moveTo(6, 2.2);
      ctx.lineTo(W - 6, 2.2);
      ctx.strokeStyle = th.highlight;
      ctx.lineWidth = 1;
      ctx.stroke();

      const barGrad = ctx.createLinearGradient(1.5, 0, W - 1.5, 0);
      barGrad.addColorStop(0, th.accent);
      barGrad.addColorStop(0.36, th.seal);
      barGrad.addColorStop(0.84, "rgba(0,0,0,0)");
      roundRectPath(ctx, 1.5, 1.2, W - 3, 2.6, 1.3);
      ctx.fillStyle = barGrad;
      ctx.fill();

      // Oriental corner brackets
      ctx.strokeStyle = th.corner;
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.moveTo(8.5, 18); ctx.lineTo(8.5, 8.5); ctx.lineTo(18, 8.5);
      ctx.moveTo(W - 18, 8.5); ctx.lineTo(W - 8.5, 8.5); ctx.lineTo(W - 8.5, 18);
      ctx.moveTo(8.5, H - 18); ctx.lineTo(8.5, H - 8.5); ctx.lineTo(18, H - 8.5);
      ctx.moveTo(W - 18, H - 8.5); ctx.lineTo(W - 8.5, H - 8.5); ctx.lineTo(W - 8.5, H - 18);
      ctx.stroke();

      // 2. Header title + stat pills
      roundRectPath(ctx, 22, 20, 22, 3.2, 1.5);
      ctx.fillStyle = th.seal;
      ctx.fill();

      ctx.fillStyle = th.text;
      ctx.font = "700 16.5px 'Songti SC','STSong','Noto Serif CJK SC',SimSun,Georgia,serif";
      ctx.fillText(this.meta.title, 52, 34);

      ctx.fillStyle = th.muted;
      ctx.font = "11.8px system-ui,-apple-system,'PingFang SC','Microsoft YaHei UI',sans-serif";
      ctx.fillText(`·  ${this.meta.subtitle}`, 148, 33.5);

      const pills = [
        ["年度提交", String(this.calendar.total || 0), th.seal],
        ["活跃日", `${this.calendar.active_days || 0}d`, th.accent],
        ["最长连胜", `${this.calendar.longest_streak || 0}d`, th.accent],
      ];
      let px = 858;
      for (let i = pills.length - 1; i >= 0; i--) {
        const [label, val, col] = pills[i];
        const pw = Math.max(92, label.length * 11 + val.length * 7.5 + 28);
        px -= pw;
        roundRectPath(ctx, px, 17, pw, 24, 3.5);
        ctx.fillStyle = th.surfaceElevated;
        ctx.fill();
        ctx.strokeStyle = th.borderStrong;
        ctx.lineWidth = 1;
        ctx.stroke();

        roundRectPath(ctx, px + 1, 18, 3, 22, 1.2);
        ctx.fillStyle = col;
        ctx.fill();

        ctx.fillStyle = th.muted;
        ctx.font = "10.2px system-ui,'Microsoft YaHei UI',sans-serif";
        ctx.textAlign = "left";
        ctx.fillText(label, px + 11, 32.5);

        ctx.fillStyle = col;
        ctx.font = "700 11.2px 'JetBrains Mono',Consolas,monospace";
        ctx.textAlign = "right";
        ctx.fillText(val, px + pw - 9, 32.8);
        ctx.textAlign = "left";
        px -= 8;
      }

      // 3. Clipped Pond Basin
      ctx.save();
      roundRectPath(ctx, POND.x, POND.y, POND.w, POND.h, 4.5);
      ctx.clip();

      const bgImg = this.bgImages[this.themeName];
      if (bgImg) {
        ctx.drawImage(bgImg, POND.x, POND.y, POND.w, POND.h);
      } else {
        ctx.fillStyle = isDark ? "#0D1A26" : "#E1ECE7";
        ctx.fillRect(POND.x, POND.y, POND.w, POND.h);
      }

      // Top veil + lunar months
      ctx.fillStyle = th.veil;
      ctx.fillRect(POND.x, POND.y, POND.w, 28);

      const weeks = this.calendar.weeks || [];
      const nWeeks = Math.max(1, weeks.length);
      const cellStep = 14.5;
      const cellSize = 11.2;
      const gridW = nWeeks * cellStep;
      const gridX = POND.x + (POND.w - gridW) / 2 + 3;
      const gridY = POND.y + 34;

      let lastMonth = -1;
      let lastLabelX = -999;
      ctx.font = "700 10.4px 'Songti SC','STSong','Noto Serif CJK SC',SimSun,serif";
      ctx.fillStyle = isDark ? "rgba(179,195,212,0.82)" : "rgba(21,24,23,0.82)";
      for (let wi = 0; wi < weeks.length; wi++) {
        const wk = weeks[wi];
        const first = wk.find((d) => d !== null);
        if (!first) continue;
        const m = parseInt(first.date.slice(5, 7), 10);
        const cx = gridX + wi * cellStep;
        if (m !== lastMonth) {
          if (wi === 0 && nWeeks > 3) {
            const nxt = weeks[2].find((d) => d !== null);
            if (nxt && parseInt(nxt.date.slice(5, 7), 10) !== m) {
              lastMonth = m;
              continue;
            }
          }
          if (cx - lastLabelX >= 44) {
            ctx.fillText(ZH_MONTHS[(m - 1) % 12], cx, POND.y + 21.5);
            lastLabelX = cx;
          }
          lastMonth = m;
        }
      }

      // Contribution matrix
      for (let wi = 0; wi < weeks.length; wi++) {
        const wk = weeks[wi];
        for (let di = 0; di < wk.length; di++) {
          const day = wk[di];
          if (!day) continue;
          const lvl = clamp(parseInt(day.level || 0, 10), 0, 4);
          const cx = gridX + wi * cellStep;
          const cy = gridY + di * 15.6;
          if (lvl === 0) {
            ctx.save();
            ctx.globalAlpha = th.zeroAlpha;
            roundRectPath(ctx, cx, cy, cellSize, cellSize, 3.0);
            ctx.fillStyle = th.levels[0];
            ctx.fill();
            ctx.restore();
            roundRectPath(ctx, cx, cy, cellSize, cellSize, 3.0);
            ctx.strokeStyle = th.zeroStroke;
            ctx.lineWidth = 0.6;
            ctx.stroke();
          } else {
            if (lvl >= 3) {
              ctx.save();
              ctx.globalAlpha = 0.24;
              roundRectPath(ctx, cx - 1.2, cy - 1.2, cellSize + 2.4, cellSize + 2.4, 4.0);
              ctx.fillStyle = lvl === 4 && isDark ? th.seal : th.accent;
              ctx.fill();
              ctx.restore();
            }
            roundRectPath(ctx, cx, cy, cellSize, cellSize, 3.2);
            ctx.fillStyle = th.levels[lvl];
            ctx.fill();
          }
        }
      }

      // Ripples
      for (let i = 0; i < this.ripples.length; i++) {
        const rp = this.ripples[i];
        const fade = 1 - rp.life / rp.dur;
        ctx.save();
        ctx.globalAlpha = rp.alpha * fade;
        ctx.beginPath();
        ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
        ctx.strokeStyle = th.ripple;
        ctx.lineWidth = 1.3 * fade + 0.35;
        ctx.stroke();
        if (rp.r > 9) {
          ctx.beginPath();
          ctx.arc(rp.x, rp.y, rp.r * 0.58, 0, Math.PI * 2);
          ctx.lineWidth = 0.8 * fade;
          ctx.stroke();
        }
        ctx.restore();
      }

      // Floating fish food pellets
      for (let i = 0; i < this.foods.length; i++) {
        const f = this.foods[i];
        const bob = Math.sin(f.phase) * 0.9;
        ctx.save();
        ctx.beginPath();
        ctx.arc(f.x, f.y + bob, f.r + 2.2, 0, Math.PI * 2);
        ctx.fillStyle = th.foodGlow;
        ctx.fill();
        ctx.beginPath();
        ctx.arc(f.x, f.y + bob, f.r, 0, Math.PI * 2);
        ctx.fillStyle = th.foodFill;
        ctx.fill();
        ctx.restore();
      }

      // Bubbles
      for (let i = 0; i < this.bubbles.length; i++) {
        const b = this.bubbles[i];
        const fade = 1 - b.life / b.dur;
        ctx.save();
        ctx.globalAlpha = 0.65 * fade;
        ctx.beginPath();
        ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2);
        ctx.strokeStyle = th.bubble;
        ctx.lineWidth = 0.85;
        ctx.stroke();
        ctx.restore();
      }

      // 3 Lively Spine-IK Gongbi Koi
      for (let i = 0; i < this.kois.length; i++) {
        const k = this.kois[i];
        k.draw(ctx, this.sprites[k.spriteKey], isDark);
      }

      // Subtle ownership watermark
      ctx.save();
      ctx.globalAlpha = 0.38;
      ctx.fillStyle = th.muted;
      ctx.font = "8.2px 'JetBrains Mono',Consolas,monospace";
      ctx.textAlign = "right";
      const ownerMark = (this.data && this.data.owner) ? this.data.owner : "yuan su";
      ctx.fillText(`© ${ownerMark} · 等我半盏茶`, POND.x + POND.w - 10, POND.y + POND.h - 7);
      ctx.restore();

      ctx.restore(); // End pond clip

      // Pond border & inner specular
      roundRectPath(ctx, POND.x, POND.y, POND.w, POND.h, 4.5);
      ctx.strokeStyle = th.pondBorder;
      ctx.lineWidth = 1.25;
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(POND.x + 4, POND.y + 1.2);
      ctx.lineTo(POND.x + POND.w - 4, POND.y + 1.2);
      ctx.strokeStyle = th.highlight;
      ctx.lineWidth = 0.9;
      ctx.stroke();

      // 4. Footer legend & interactive guide + Han seal
      ctx.fillStyle = th.muted;
      ctx.font = "700 11px 'Songti SC','STSong','Noto Serif CJK SC',SimSun,serif";
      ctx.fillText("墨韵热度", 24, 231.5);

      ctx.fillStyle = th.subtle;
      ctx.font = "10px system-ui,'Microsoft YaHei UI',sans-serif";
      ctx.fillText("淡", 80, 231.2);
      for (let i = 0; i < 5; i++) {
        roundRectPath(ctx, 96 + i * 16, 222, 11, 11, 2.5);
        ctx.fillStyle = th.levels[i];
        ctx.fill();
        ctx.strokeStyle = th.border;
        ctx.lineWidth = 0.6;
        ctx.stroke();
      }
      ctx.fillStyle = th.subtle;
      ctx.fillText("浓", 182, 231.2);

      ctx.fillStyle = th.muted;
      ctx.font = "11.2px 'Songti SC','STSong','Noto Serif CJK SC',SimSun,serif";
      ctx.textAlign = "right";
      ctx.fillText(this.meta.poetic_note, 810, 231.5);
      ctx.textAlign = "left";

      roundRectPath(ctx, 820, 217.5, 36, 19, 2.5);
      ctx.fillStyle = th.seal;
      ctx.fill();
      roundRectPath(ctx, 822, 219.5, 32, 15, 1.5);
      ctx.strokeStyle = th.sealFg;
      ctx.globalAlpha = 0.65;
      ctx.lineWidth = 0.8;
      ctx.stroke();
      ctx.globalAlpha = 1;

      ctx.fillStyle = th.sealFg;
      ctx.font = "700 10.5px 'Songti SC','STSong','Noto Serif CJK SC',SimSun,serif";
      ctx.textAlign = "center";
      ctx.fillText(this.meta.seal_chars, 838, 230.8);
      ctx.textAlign = "left";

      ctx.restore();
    }
  }

  global.InteractiveKoiPond = InteractiveKoiPond;
})(window);
