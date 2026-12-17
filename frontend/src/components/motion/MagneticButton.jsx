import React, { useEffect, useRef, useState } from 'react';
import { motion, useMotionValue, useReducedMotion, useSpring } from 'motion/react';

const MAX_OFFSET_PX = 10;

export default function MagneticButton({
  children,
  className = '',
  disabled = false,
  type = 'button',
  onClick,
  ariaLabel,
  ...rest
}) {
  const shouldReduceMotion = useReducedMotion();
  const [finePointer, setFinePointer] = useState(false);
  const buttonRef = useRef(null);

  const rawX = useMotionValue(0);
  const rawY = useMotionValue(0);
  const springX = useSpring(rawX, { stiffness: 260, damping: 22, mass: 0.5 });
  const springY = useSpring(rawY, { stiffness: 260, damping: 22, mass: 0.5 });

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(hover: hover) and (pointer: fine)');
    setFinePointer(mq.matches);
    const handler = (e) => setFinePointer(e.matches);
    mq.addEventListener?.('change', handler);
    return () => mq.removeEventListener?.('change', handler);
  }, []);

  const magneticEnabled = finePointer && !shouldReduceMotion && !disabled;

  const handlePointerMove = (e) => {
    if (!magneticEnabled || !buttonRef.current) return;
    const rect = buttonRef.current.getBoundingClientRect();
    const relX = (e.clientX - (rect.left + rect.width / 2)) / (rect.width / 2);
    const relY = (e.clientY - (rect.top + rect.height / 2)) / (rect.height / 2);
    rawX.set(Math.max(-MAX_OFFSET_PX, Math.min(MAX_OFFSET_PX, relX * MAX_OFFSET_PX)));
    rawY.set(Math.max(-MAX_OFFSET_PX, Math.min(MAX_OFFSET_PX, relY * MAX_OFFSET_PX)));
  };

  const handlePointerLeave = () => {
    rawX.set(0);
    rawY.set(0);
  };

  return (
    <motion.button
      ref={buttonRef}
      type={type}
      disabled={disabled}
      onClick={onClick}
      aria-label={ariaLabel}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      onPointerCancel={handlePointerLeave}
      style={magneticEnabled ? { x: springX, y: springY } : undefined}
      whileTap={shouldReduceMotion || disabled ? undefined : { scale: 0.97 }}
      transition={{ duration: 0.14, ease: [0.23, 1, 0.32, 1] }}
      className={className}
      {...rest}
    >
      {children}
    </motion.button>
  );
}
