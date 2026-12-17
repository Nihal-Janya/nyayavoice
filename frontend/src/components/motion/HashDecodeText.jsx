import React, { useEffect, useState } from 'react';
import { useReducedMotion } from 'motion/react';

const HEX_CHARS = '0123456789abcdef';

/**
 * Monospace SHA-256 scramble-to-lock reveal.
 */
export default function HashDecodeText({ hash = '', className = '' }) {
  const shouldReduceMotion = useReducedMotion();
  const [display, setDisplay] = useState(hash);

  useEffect(() => {
    if (!hash) {
      setDisplay('');
      return;
    }
    if (shouldReduceMotion) {
      setDisplay(hash);
      return;
    }

    let frame = 0;
    const totalFrames = 18;
    const len = hash.length;
    let rafId = null;
    let lastTick = 0;

    const tick = (now) => {
      if (now - lastTick >= 24) {
        lastTick = now;
        frame += 1;
        const lockedCount = Math.floor((frame / totalFrames) * len);
        let out = '';
        for (let i = 0; i < len; i += 1) {
          if (i < lockedCount) {
            out += hash[i];
          } else {
            out += HEX_CHARS[(i * 7 + frame * 5) % HEX_CHARS.length];
          }
        }
        setDisplay(out);
        if (frame >= totalFrames) {
          setDisplay(hash);
          return;
        }
      }
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, [hash, shouldReduceMotion]);

  return (
    <code
      translate="no"
      className={`font-mono tabular-nums break-all select-all ${className}`}
    >
      {display}
    </code>
  );
}
