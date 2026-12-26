/**
 * 茶室三花动态桌宠引擎 v2 (Fluid 60fps Physics & 4-Frame Animated Teahouse Calico Pet)
 *
 * Smooth animation upgrades:
 * - 4-frame centroid-aligned walk cycle synced directly to real travel distance (zero foot-sliding)
 * - Smooth acceleration & arrival deceleration steering (no abrupt constant-speed stops)
 * - Spring-damped smooth horizontal turn (renderFacing eases cleanly across 0 instead of snapping)
 * - Secondary motion on every pose: progressive stretch curve, rhythmic paw-wave bounce,
 *   affectionate purr squash-and-tilt, parabolic pounce leap, and motionless basket/teapot base
 */
(function (global) {
  "use strict";

  const W = 880;
  const H = 224;
  const STAGE = { minX: 436, maxX: 790, minY: 148, maxY: 184 };
  const BASKET = { x: 696, y: 120, w: 222, h: 94 };
  const BASKET_EXIT = { x: 616, y: 164 };
  const TEA_SET_BOX = { x: 716, y: 82, w: 94, h: 86 };

  function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function loadImg(src) {
    return new Promise((resolve) => {
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => resolve(null);
      im.src = src;
    });
  }

  class TeahouseCatPet {
    constructor(canvas, opts) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.themeName = opts.theme || "light";
      this.basePath = opts.basePath || "../assets/pet/sprites/";

      this.sprites = {};
      this.ready = false;

      // State & elapsed time inside current state (for progressive animation curves)
      this.state = "wave";
      this.stateTimer = 2.4;
      this.stateDuration = 2.4;
      this.stateElapsed = 0;
      this.afterWalkState = null;

      // Smooth physics position & velocity
      this.x = 568;
      this.y = 166;
      this.vx = 0;
      this.vy = 0;
      this.facing = 1;       // logical target facing: +1 right, -1 left
      this.renderFacing = 1; // spring-smoothed horizontal scale factor for silky turns
      this.targetX = this.x;
      this.targetY = this.y;

      // Distance-driven walk cycle & secondary motion springs
      this.walkDist = 0;
      this.breathPhase = 0;
      this.hopOffset = 0;
      this.hopVel = 0;
      this.squashX = 1;
      this.squashY = 1;
      this.squashVelX = 0;
      this.squashVelY = 0;
      this.bodyTilt = 0;
      this.teaShake = 0;

      // Interaction state
      this.mouse = { x: -999, y: -999, prevX: -999, prevY: -999, inside: false };
      this.petRubDist = 0;
      this.petDecayTimer = 0;
      this.clickTimes = [];
      this.greetedOnEnter = false;
      this.awakeTime = 0;

      // Particles & drifting tea leaves
      this.particles = [];
      this.leaves = [];
      this.steamTimer = 0;
      this.zzzTimer = 0;
      this.purrHeartTimer = 0;
      this.lastTime = 0;

      this._setupDPR();
      this._bindEvents();
      this._loadSprites();
      this.start();
    }

    _setupDPR() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.dpr = dpr;
      this.canvas.width = Math.round(W * dpr);
      this.canvas.height = Math.round(H * dpr);
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    async _loadSprites() {
      const keys = [
        ["basketEmpty", "basket-empty.png"],
        ["basketNap", "basket-nap.png"],
        ["walk1", "walk-1.png"],
        ["walk2", "walk-2.png"],
        ["walk3", "walk-3.png"],
        ["walk4", "walk-4.png"],
        ["purr", "purr.png"],
        ["stretch", "stretch.png"],
        ["hop", "hop.png"],
        ["wave", "wave-clean.png"],
      ];
      const loaded = await Promise.all(keys.map(([, file]) => loadImg(this.basePath + file)));
      keys.forEach(([k], i) => {
        this.sprites[k] = loaded[i];
      });
      // Fallback if 4-frame sprites are still loading or absent
      if (!this.sprites.walk3) this.sprites.walk3 = this.sprites.walk1;
      if (!this.sprites.walk4) this.sprites.walk4 = this.sprites.walk2;
      this.ready = true;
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

    _catHitTest(px, py) {
      if (this.state === "nap") {
        const bx = BASKET.x - 42;
        const by = BASKET.y + 8;
        return Math.hypot(px - bx, py - by) < 52;
      }
      return Math.abs(px - this.x) < 42 && py >= this.y - 78 && py <= this.y + 12;
    }

    _teaHitTest(px, py) {
      return (
        px >= TEA_SET_BOX.x &&
        px <= TEA_SET_BOX.x + TEA_SET_BOX.w &&
        py >= TEA_SET_BOX.y &&
        py <= TEA_SET_BOX.y + TEA_SET_BOX.h
      );
    }

    _inLounge(px, py) {
      return px >= 412 && px <= 848 && py >= 26 && py <= 204;
    }

    _spawnParticle(kind, x, y, opts = {}) {
      this.particles.push({
        kind,
        x,
        y,
        vx: opts.vx || (Math.random() - 0.5) * 14,
        vy: opts.vy || -22 - Math.random() * 14,
        life: 0,
        dur: opts.dur || 1.15,
      });
      if (this.particles.length > 44) this.particles.shift();
    }

    _spawnLeaf(tx, ty) {
      const targetX = clamp(tx, STAGE.minX + 18, STAGE.maxX - 36);
      const targetY = clamp(ty, STAGE.minY + 6, STAGE.maxY - 4);
      this.leaves.push({
        x: targetX + (Math.random() - 0.5) * 24,
        y: Math.max(30, targetY - 68),
        targetX,
        targetY,
        sway: Math.random() * Math.PI * 2,
        landed: false,
        life: 0,
        maxLife: 12,
      });
      if (this.leaves.length > 6) this.leaves.shift();
    }

    _impulseSquash(sx, sy) {
      // Soft spring-driven squash/stretch so state transitions feel cushioned, never snappy
      this.squashX = sx;
      this.squashY = sy;
    }

    _setState(next, duration) {
      const prev = this.state;
      this.state = next;
      this.stateTimer = duration;
      this.stateDuration = Math.max(0.1, duration);
      this.stateElapsed = 0;

      if (prev !== next) {
        if (next === "walk") this._impulseSquash(1.06, 0.94);
        else if (next === "sit" || next === "purr") this._impulseSquash(1.08, 0.92);
        else if (next === "wave") this._impulseSquash(0.94, 1.07);
        else if (next === "stretch") this._impulseSquash(0.95, 1.05);
      }
      if (next === "nap") {
        this.awakeTime = 0;
        this.vx = 0;
        this.vy = 0;
        this.hopOffset = 0;
        this.hopVel = 0;
      }
    }

    _wakeUpAndGo(tx, ty, afterState) {
      this.x = BASKET_EXIT.x;
      this.y = BASKET_EXIT.y;
      this.vx = 0;
      this.vy = 0;
      this.targetX = clamp(tx, STAGE.minX, STAGE.maxX);
      this.targetY = clamp(ty, STAGE.minY, STAGE.maxY);
      this.afterWalkState = afterState || "sit";
      this._setState("walk", 6.5);
      this.hopVel = -78;
    }

    _bindEvents() {
      const onMove = (e) => {
        const pt = this._canvasPos(e);
        const onCat = this._catHitTest(pt.x, pt.y);
        const onTea = this._teaHitTest(pt.x, pt.y);
        this.canvas.style.cursor = onCat || onTea ? "pointer" : "default";

        // Petting detection: rubbing cursor gently across the cat
        if (onCat && this.mouse.inside) {
          const d = Math.hypot(pt.x - this.mouse.prevX, pt.y - this.mouse.prevY);
          this.petRubDist += d;
          this.petDecayTimer = 0.45;
          if (this.petRubDist > 50) {
            this.petRubDist = 0;
            if (this.state === "nap") {
              this._spawnParticle("heart", BASKET.x - 42 + (Math.random() - 0.5) * 20, BASKET.y - 24, { dur: 1.3 });
            } else if (this.state !== "startle") {
              if (this.state !== "purr") this._setState("purr", 2.4);
              else this.stateTimer = Math.max(this.stateTimer, 1.8);
              this._impulseSquash(1.11, 0.89);
              this._spawnParticle("heart", this.x + (Math.random() - 0.5) * 18, this.y - 68, { dur: 1.2 });
              if (Math.random() < 0.55) {
                this._spawnParticle("note", this.x + 18, this.y - 62, { dur: 1.1 });
              }
            }
          }
        }

        const inLounge = this._inLounge(pt.x, pt.y);
        if (inLounge && !this.greetedOnEnter && this.state === "sit") {
          this.greetedOnEnter = true;
          this.facing = pt.x >= this.x ? 1 : -1;
          this._setState("wave", 1.9);
        }
        if (!inLounge) this.greetedOnEnter = false;

        this.mouse.prevX = pt.x;
        this.mouse.prevY = pt.y;
        this.mouse.x = pt.x;
        this.mouse.y = pt.y;
        this.mouse.inside = true;
      };

      const onLeave = () => {
        this.mouse.inside = false;
        this.greetedOnEnter = false;
      };

      const onDown = (e) => {
        if (e.button !== 0) return;
        const pt = this._canvasPos(e);
        if (!this._inLounge(pt.x, pt.y)) return;

        // 1. Clicked the cat
        if (this._catHitTest(pt.x, pt.y)) {
          const now = performance.now();
          this.clickTimes.push(now);
          this.clickTimes = this.clickTimes.filter((t) => now - t < 1150);

          if (this.state === "nap") {
            this.x = BASKET_EXIT.x;
            this.y = BASKET_EXIT.y;
            this.facing = -1;
            this.renderFacing = -1;
            this._setState("stretch", 2.1);
            this._spawnParticle("sparkle", this.x, this.y - 54, { dur: 0.85 });
            return;
          }

          if (this.clickTimes.length >= 3) {
            this.clickTimes = [];
            this._setState("startle", 0.68);
            this.hopVel = -175;
            this._impulseSquash(0.84, 1.20);
            this._spawnParticle("bang", this.x + 26, this.y - 86, { dur: 0.9 });
            const fleeX = this.x > 610 ? 472 + Math.random() * 65 : 655 + Math.random() * 65;
            this.targetX = clamp(fleeX, STAGE.minX, STAGE.maxX - 40);
            this.targetY = clamp(STAGE.minY + Math.random() * (STAGE.maxY - STAGE.minY), STAGE.minY, STAGE.maxY);
            return;
          }

          // Single click: cheerful hop + wave + heart
          this.facing = pt.x >= this.x ? 1 : -1;
          this._setState("wave", 1.9);
          this.hopVel = -96;
          this._impulseSquash(0.90, 1.12);
          this._spawnParticle("heart", this.x + (Math.random() - 0.5) * 14, this.y - 70, { dur: 1.2 });
          return;
        }

        // 2. Clicked porcelain tea set -> warm steam burst & cat trots over to sniff
        if (this._teaHitTest(pt.x, pt.y)) {
          this.teaShake = 0.45;
          for (let i = 0; i < 4; i++) {
            this._spawnParticle("steam", TEA_SET_BOX.x + 26 + Math.random() * 44, TEA_SET_BOX.y + 18, {
              vx: (Math.random() - 0.5) * 10,
              vy: -18 - Math.random() * 14,
              dur: 1.5,
            });
          }
          if (this.state === "nap") {
            this._wakeUpAndGo(688, 168, "sniff_tea");
          } else if (this.state !== "startle") {
            this.targetX = 688;
            this.targetY = 168;
            this.afterWalkState = "sniff_tea";
            this._setState("walk", 5.5);
          }
          return;
        }

        // 3. Clicked open floor -> drop drifting green tea leaf for cat to chase & pounce!
        this._spawnLeaf(pt.x, pt.y);
        if (this.state === "nap") {
          this._wakeUpAndGo(pt.x, pt.y, "pounce");
        } else if (this.state !== "startle") {
          this.targetX = clamp(pt.x, STAGE.minX + 12, STAGE.maxX - 30);
          this.targetY = clamp(pt.y, STAGE.minY + 4, STAGE.maxY - 4);
          this.afterWalkState = "pounce";
          this._setState("walk", 5.5);
        }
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
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }

    _pickNextAutonomousAction() {
      if (this.awakeTime > 28 && Math.random() < 0.6) {
        this.targetX = BASKET_EXIT.x;
        this.targetY = BASKET_EXIT.y;
        this.afterWalkState = "nap";
        this._setState("walk", 6.5);
        return;
      }

      const roll = Math.random();
      if (roll < 0.50) {
        this.targetX = STAGE.minX + 18 + Math.random() * (STAGE.maxX - STAGE.minX - 66);
        this.targetY = STAGE.minY + 4 + Math.random() * (STAGE.maxY - STAGE.minY - 8);
        this.afterWalkState = Math.random() < 0.6 ? "sit" : "wave";
        this._setState("walk", 6.8);
      } else if (roll < 0.70) {
        const lx = STAGE.minX + 35 + Math.random() * 210;
        const ly = STAGE.minY + 12 + Math.random() * 24;
        this._spawnLeaf(lx, ly);
        this.targetX = lx;
        this.targetY = ly;
        this.afterWalkState = "pounce";
        this._setState("walk", 5.5);
      } else if (roll < 0.85) {
        this._setState("stretch", 2.2);
      } else {
        this._setState("sit", 2.8 + Math.random() * 1.8);
      }
    }

    _update(dt) {
      this.breathPhase += dt * 3.0;
      this.stateElapsed += dt;
      if (this.state !== "nap") this.awakeTime += dt;
      if (this.teaShake > 0) this.teaShake = Math.max(0, this.teaShake - dt);

      if (this.petDecayTimer > 0) this.petDecayTimer -= dt;
      else this.petRubDist = Math.max(0, this.petRubDist - dt * 90);

      // Spring physics for squash & stretch (smooth harmonic overshoot)
      const kSpring = 180;
      const damp = 14;
      this.squashVelX += ((1 - this.squashX) * kSpring - this.squashVelX * damp) * dt;
      this.squashVelY += ((1 - this.squashY) * kSpring - this.squashVelY * damp) * dt;
      this.squashX += this.squashVelX * dt;
      this.squashY += this.squashVelY * dt;

      // Smooth horizontal turning (prevents harsh instant flip!)
      const turnSpeed = 14.0;
      this.renderFacing += (this.facing - this.renderFacing) * Math.min(1, dt * turnSpeed);
      if (Math.abs(this.renderFacing) < 0.14) {
        // Avoid paper-thin zero-width frame right at the midpoint
        this.renderFacing = this.facing >= 0 ? 0.14 : -0.14;
      }

      // Gravity for hops & parabolic pounces
      if (this.hopOffset < 0 || this.hopVel !== 0) {
        this.hopOffset += this.hopVel * dt;
        this.hopVel += 580 * dt;
        if (this.hopOffset >= 0) {
          this.hopOffset = 0;
          this.hopVel = 0;
          this._impulseSquash(1.13, 0.87);
        }
      }

      // Continuous gentle tea steam
      this.steamTimer -= dt;
      if (this.steamTimer <= 0) {
        this.steamTimer = 0.68 + Math.random() * 0.42;
        this._spawnParticle("steam", TEA_SET_BOX.x + 56 + (Math.random() - 0.5) * 12, TEA_SET_BOX.y + 22, {
          vx: (Math.random() - 0.5) * 6,
          vy: -13 - Math.random() * 6,
          dur: 1.85,
        });
      }

      // Update drifting leaves
      for (let i = this.leaves.length - 1; i >= 0; i--) {
        const lf = this.leaves[i];
        lf.life += dt;
        if (!lf.landed) {
          lf.sway += dt * 4.4;
          lf.y += 38 * dt;
          lf.x += Math.sin(lf.sway) * 20 * dt;
          if (lf.y >= lf.targetY) {
            lf.y = lf.targetY;
            lf.landed = true;
          }
        }
        if (lf.life > lf.maxLife) this.leaves.splice(i, 1);
      }

      this.stateTimer -= dt;
      let targetTilt = 0;

      if (this.state === "nap") {
        this.zzzTimer -= dt;
        if (this.zzzTimer <= 0) {
          this.zzzTimer = 1.45;
          this._spawnParticle("zzz", BASKET.x - 16, BASKET.y - 26, { vx: 7, vy: -14, dur: 1.7 });
        }
        if (this.stateTimer <= 0) {
          this.x = BASKET_EXIT.x;
          this.y = BASKET_EXIT.y;
          this.facing = -1;
          this.renderFacing = -1;
          this._setState("stretch", 2.2);
        }
      } else if (this.state === "walk") {
        // Smooth steering with acceleration + arrival deceleration
        const dx = this.targetX - this.x;
        const dy = this.targetY - this.y;
        const dist = Math.hypot(dx, dy);
        const maxSpd = this.afterWalkState === "pounce" ? 118 : 82;
        const stopRadius = this.afterWalkState === "pounce" ? 34 : 8;

        if (dist > stopRadius) {
          if (Math.abs(dx) > 4) this.facing = dx >= 0 ? 1 : -1;
          // Arrival slow-down envelope within 48px of target (skipped for pounce leap)
          const arriveFactor = this.afterWalkState === "pounce" ? 1.0 : clamp(dist / 48, 0.28, 1.0);
          const desVx = (dx / dist) * maxSpd * arriveFactor;
          const desVy = (dy / dist) * maxSpd * arriveFactor;
          const accel = 7.5;
          this.vx += (desVx - this.vx) * Math.min(1, dt * accel);
          this.vy += (desVy - this.vy) * Math.min(1, dt * accel);

          const stepDist = Math.hypot(this.vx * dt, this.vy * dt);
          this.x = clamp(this.x + this.vx * dt, STAGE.minX, STAGE.maxX);
          this.y = clamp(this.y + this.vy * dt, STAGE.minY, STAGE.maxY);
          this.walkDist += stepDist;
          // Slight natural forward lean proportional to horizontal speed
          targetTilt = clamp(this.vx / maxSpd, -1, 1) * 0.045;
        } else {
          const next = this.afterWalkState || "sit";
          this.afterWalkState = null;
          if (next === "pounce") {
            // Launch into a forward parabolic pounce onto the leaf!
            this._setState("pounce", 0.72);
            this.hopVel = -142;
            this.vx = (dx / Math.max(1, dist)) * 88;
            this.vy = (dy / Math.max(1, dist)) * 32;
            this._impulseSquash(0.88, 1.16);
          } else if (next === "nap") {
            this._setState("nap", 11 + Math.random() * 7);
          } else if (next === "sniff_tea") {
            this.vx = 0;
            this.vy = 0;
            this.facing = 1;
            this._setState("purr", 2.4);
            this._spawnParticle("heart", this.x + 14, this.y - 64, { dur: 1.25 });
          } else {
            this.vx *= 0.25;
            this.vy *= 0.25;
            this._setState(next, 2.5 + Math.random() * 1.6);
          }
        }
        if (this.stateTimer <= 0) {
          this.vx = 0;
          this.vy = 0;
          this._setState("sit", 2.2);
        }
      } else if (this.state === "pounce") {
        // Carry forward momentum smoothly through the parabolic leap
        this.x = clamp(this.x + this.vx * dt, STAGE.minX, STAGE.maxX);
        this.y = clamp(this.y + this.vy * dt, STAGE.minY, STAGE.maxY);
        this.vx *= Math.pow(0.08, dt);
        this.vy *= Math.pow(0.08, dt);
        targetTilt = clamp(this.hopVel / 320, -0.18, 0.16) * this.facing;
        // Pop nearby leaf on landing / mid-pounce
        for (let i = this.leaves.length - 1; i >= 0; i--) {
          if (Math.hypot(this.leaves[i].x - this.x, this.leaves[i].y - this.y) < 42) {
            for (let k = 0; k < 5; k++) {
              this._spawnParticle("sparkle", this.leaves[i].x, this.leaves[i].y, {
                vx: (Math.random() - 0.5) * 54,
                vy: -26 - Math.random() * 34,
                dur: 0.78,
              });
            }
            this.leaves.splice(i, 1);
          }
        }
        if (this.stateTimer <= 0 && this.hopOffset >= 0) {
          this.vx = 0;
          this.vy = 0;
          this._setState("sit", 1.8);
        }
      } else if (this.state === "purr") {
        this.vx *= Math.pow(0.02, dt);
        this.vy *= Math.pow(0.02, dt);
        this.purrHeartTimer -= dt;
        if (this.purrHeartTimer <= 0) {
          this.purrHeartTimer = 0.82;
          this._spawnParticle("heart", this.x + (Math.random() - 0.5) * 24, this.y - 68, { dur: 1.15 });
        }
        targetTilt = Math.sin(this.stateElapsed * 4.2) * 0.055;
        if (this.stateTimer <= 0) this._pickNextAutonomousAction();
      } else if (this.state === "wave") {
        this.vx *= Math.pow(0.02, dt);
        this.vy *= Math.pow(0.02, dt);
        targetTilt = Math.sin(this.stateElapsed * 7.5) * 0.065;
        if (this.stateTimer <= 0) this._pickNextAutonomousAction();
      } else if (this.state === "startle") {
        if (this.stateTimer <= 0 && this.hopOffset >= 0) {
          this.afterWalkState = "sit";
          this._setState("walk", 3.8);
        }
      } else {
        // sit, stretch
        this.vx *= Math.pow(0.02, dt);
        this.vy *= Math.pow(0.02, dt);
        if (this.stateTimer <= 0) this._pickNextAutonomousAction();
      }

      // Smoothly ease body tilt
      this.bodyTilt += (targetTilt - this.bodyTilt) * Math.min(1, dt * 12);

      // Update particles
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const p = this.particles[i];
        p.life += dt;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        if (p.kind === "steam") p.x += Math.sin(p.life * 3.5) * 5 * dt;
        if (p.life >= p.dur) this.particles.splice(i, 1);
      }
    }

    _drawPixelHeart(ctx, x, y, scale, alpha, isDark) {
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.translate(x, y);
      ctx.scale(scale, scale);
      ctx.fillStyle = isDark ? "#F27B6D" : "#D13B2B";
      const px = 2;
      const pts = [
        [-2, -2], [-1, -2], [1, -2], [2, -2],
        [-3, -1], [-2, -1], [-1, -1], [0, -1], [1, -1], [2, -1], [3, -1],
        [-3, 0], [-2, 0], [-1, 0], [0, 0], [1, 0], [2, 0], [3, 0],
        [-2, 1], [-1, 1], [0, 1], [1, 1], [2, 1],
        [-1, 2], [0, 2], [1, 2],
        [0, 3],
      ];
      for (let i = 0; i < pts.length; i++) {
        ctx.fillRect(pts[i][0] * px, pts[i][1] * px, px, px);
      }
      ctx.restore();
    }

    _render() {
      const ctx = this.ctx;
      const isDark = this.themeName === "dark";
      ctx.clearRect(0, 0, W, H);
      if (!this.ready) return;

      // 1. Basket & porcelain tea set (steady & rock-solid, no weird whole-prop stretching!)
      const shakeX = this.teaShake > 0 ? Math.sin(this.teaShake * 55) * 2.0 : 0;
      const basketSprite = this.state === "nap" ? this.sprites.basketNap : this.sprites.basketEmpty;
      if (basketSprite) {
        const bw = BASKET.w;
        const bh = bw * (basketSprite.naturalHeight / basketSprite.naturalWidth);
        ctx.save();
        ctx.fillStyle = isDark ? "rgba(0,0,0,0.28)" : "rgba(42,32,22,0.10)";
        ctx.beginPath();
        ctx.ellipse(BASKET.x + 4, BASKET.y + bh * 0.42, bw * 0.46, 11, 0, 0, Math.PI * 2);
        ctx.fill();

        ctx.drawImage(basketSprite, BASKET.x + shakeX - bw / 2, BASKET.y + bh * 0.42 - bh, bw, bh);
        ctx.restore();
      }

      // 2. Drifting / landed green tea leaves
      for (let i = 0; i < this.leaves.length; i++) {
        const lf = this.leaves[i];
        ctx.save();
        ctx.translate(lf.x, lf.y);
        ctx.rotate(lf.landed ? 0.2 : Math.sin(lf.sway) * 0.45);
        ctx.fillStyle = isDark ? "#66C2A3" : "#1E6B5C";
        ctx.beginPath();
        ctx.ellipse(0, 0, 6.5, 3.2, -0.35, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = isDark ? "#B7F0DC" : "#8ED1BC";
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(-4, 1);
        ctx.lineTo(4, -1);
        ctx.stroke();
        ctx.restore();
      }

      // 3. Living free-roaming calico cat
      if (this.state !== "nap") {
        let spr = this.sprites.wave;
        let targetH = 74;
        let bobY = 0;
        let extraScaleX = 1;
        let extraScaleY = 1;

        if (this.state === "walk") {
          // 4-frame stride cycle strictly driven by actual travel distance (zero sliding!)
          const stridePx = 15.5;
          const cycle = (this.walkDist / stridePx) % 4;
          const frameIdx = Math.floor(cycle);
          const walkFrames = [this.sprites.walk1, this.sprites.walk2, this.sprites.walk3, this.sprites.walk4];
          spr = walkFrames[frameIdx] || this.sprites.walk1;
          // Smooth double-peak gait bounce synced to passing frames (frames 1 & 3 lift slightly)
          bobY = -Math.abs(Math.sin(cycle * Math.PI * 0.5)) * 3.8;
          targetH = 72;
        } else if (this.state === "purr") {
          spr = this.sprites.purr;
          const wave = Math.sin(this.stateElapsed * 5.2);
          extraScaleX = 1 + wave * 0.042;
          extraScaleY = 1 - wave * 0.042;
          targetH = 74;
        } else if (this.state === "stretch") {
          spr = this.sprites.stretch;
          // Progressive 3-phase stretch envelope: ease-in elongate -> cozy hold -> spring back
          const u = clamp(this.stateElapsed / this.stateDuration, 0, 1);
          const env = u < 0.3 ? Math.sin((u / 0.3) * Math.PI * 0.5) : u < 0.72 ? 1.0 : Math.cos(((u - 0.72) / 0.28) * Math.PI * 0.5);
          extraScaleX = 1 + env * 0.11;
          extraScaleY = 1 - env * 0.08;
          targetH = 68;
        } else if (this.state === "startle" || this.state === "pounce") {
          spr = this.sprites.hop;
          targetH = 76;
        } else if (this.state === "sit") {
          spr = this.sprites.purr;
          const br = Math.sin(this.breathPhase * 0.9);
          extraScaleX = 1 + br * 0.018;
          extraScaleY = 1 - br * 0.018;
          targetH = 72;
        } else if (this.state === "wave") {
          spr = this.sprites.wave;
          const bounce = Math.abs(Math.sin(this.stateElapsed * 7.5));
          bobY = -bounce * 2.4;
          extraScaleY = 1 + bounce * 0.032;
          extraScaleX = 1 - bounce * 0.022;
          targetH = 74;
        }

        if (spr) {
          const drawH = targetH;
          const drawW = drawH * (spr.naturalWidth / spr.naturalHeight);
          const shadowScale = clamp(1 + (this.hopOffset + bobY) / 85, 0.52, 1.0);

          // Dynamic soft ground shadow
          ctx.save();
          ctx.fillStyle = isDark ? "rgba(0,0,0,0.34)" : "rgba(42,32,22,0.13)";
          ctx.beginPath();
          ctx.ellipse(this.x, this.y - 2, drawW * 0.33 * shadowScale, 6.2 * shadowScale, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();

          // Draw cat anchored at feet with smooth turn, tilt & elastic squash-stretch
          ctx.save();
          ctx.translate(this.x, this.y + this.hopOffset + bobY);
          ctx.rotate(this.bodyTilt);
          const nativeDir = this.state === "startle" || this.state === "pounce" ? -1 : 1;
          const flipScale = this.renderFacing * nativeDir;
          ctx.scale(flipScale * this.squashX * extraScaleX, this.squashY * extraScaleY);
          ctx.drawImage(spr, -drawW / 2, -drawH, drawW, drawH);
          ctx.restore();
        }
      }

      // 4. Particles (tea steam, Zzz, pixel hearts, music notes, startled !, green sparkles)
      for (let i = 0; i < this.particles.length; i++) {
        const p = this.particles[i];
        const t = p.life / p.dur;
        const alpha = t < 0.2 ? t / 0.2 : Math.max(0, 1 - (t - 0.2) / 0.8);

        if (p.kind === "steam") {
          ctx.save();
          ctx.globalAlpha = alpha * (isDark ? 0.34 : 0.42);
          ctx.fillStyle = isDark ? "#CFE4F7" : "#A6B5AD";
          ctx.beginPath();
          ctx.arc(p.x, p.y, 3.2 + t * 5.2, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        } else if (p.kind === "heart") {
          this._drawPixelHeart(ctx, p.x, p.y, 0.9 + t * 0.25, alpha, isDark);
        } else if (p.kind === "zzz") {
          ctx.save();
          ctx.globalAlpha = alpha * 0.85;
          ctx.fillStyle = isDark ? "#8BBBE0" : "#5D7D9E";
          ctx.font = `700 ${Math.round(10 + t * 4)}px 'JetBrains Mono',Consolas,monospace`;
          ctx.fillText("z", p.x, p.y);
          ctx.restore();
        } else if (p.kind === "note") {
          ctx.save();
          ctx.globalAlpha = alpha * 0.9;
          ctx.fillStyle = isDark ? "#E7C27D" : "#165D4F";
          ctx.font = "700 13px sans-serif";
          ctx.fillText("♪", p.x, p.y);
          ctx.restore();
        } else if (p.kind === "bang") {
          ctx.save();
          ctx.globalAlpha = alpha;
          ctx.fillStyle = isDark ? "#F27B6D" : "#C83224";
          ctx.font = "900 16px 'JetBrains Mono',Consolas,monospace";
          ctx.fillText("!", p.x, p.y);
          ctx.restore();
        } else if (p.kind === "sparkle") {
          ctx.save();
          ctx.globalAlpha = alpha;
          ctx.fillStyle = isDark ? "#76D4B2" : "#1E6B5C";
          ctx.fillRect(p.x - 2, p.y - 2, 4, 4);
          ctx.restore();
        }
      }
    }
  }

  global.TeahouseCatPet = TeahouseCatPet;
})(window);
