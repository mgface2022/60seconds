import { useId, useMemo, useRef, useState } from 'react';
import { PanResponder, StyleSheet, Text, View } from 'react-native';
import Svg, { Defs, LinearGradient, Mask, Path, Pattern, Rect, Stop } from 'react-native-svg';
import { colors } from '../theme';

type Props = {
  text: string;
  onScratchingChange?: (scratching: boolean) => void;
};

const BRUSH_SIZE = 22;
const BUCKETS = 12;
const REVEAL_RATIO = 0.55;

export function ScratchReveal({ text, onScratchingChange }: Props) {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const gradId = `foil-g-${uid}`;
  const patId = `foil-p-${uid}`;
  const maskId = `foil-m-${uid}`;

  const [size, setSize] = useState({ width: 0, height: 0 });
  const [paths, setPaths] = useState<string[]>([]);
  const [revealed, setRevealed] = useState(false);

  const boxRef = useRef<View>(null);
  const originRef = useRef({ x: 0, y: 0 });
  const measuredRef = useRef(false);
  const sizeRef = useRef(size);
  sizeRef.current = size;
  const revealedRef = useRef(revealed);
  revealedRef.current = revealed;
  const bucketsRef = useRef<Set<number>>(new Set());
  const currentPathRef = useRef('');
  const onScratchingRef = useRef(onScratchingChange);
  onScratchingRef.current = onScratchingChange;

  const markBucket = (x: number) => {
    const w = sizeRef.current.width;
    if (w <= 0) return;
    const clamped = Math.max(0, Math.min(w, x));
    const idx = Math.min(BUCKETS - 1, Math.floor((clamped / w) * BUCKETS));
    bucketsRef.current.add(idx);
    // 笔刷有一定宽度，相邻半格也算覆盖
    if (clamped - BRUSH_SIZE * 0.4 >= 0) {
      bucketsRef.current.add(Math.floor(((clamped - BRUSH_SIZE * 0.4) / w) * BUCKETS));
    }
    if (clamped + BRUSH_SIZE * 0.4 <= w) {
      bucketsRef.current.add(
        Math.min(BUCKETS - 1, Math.floor(((clamped + BRUSH_SIZE * 0.4) / w) * BUCKETS)),
      );
    }
    if (bucketsRef.current.size / BUCKETS >= REVEAL_RATIO) {
      revealedRef.current = true;
      setRevealed(true);
      onScratchingRef.current?.(false);
    }
  };

  const panResponder = useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => false,
        onMoveShouldSetPanResponder: (_evt, g) => {
          if (revealedRef.current) return false;
          // 仅在横向划动时接管手势，竖向滚动交给外层 ScrollView
          return Math.abs(g.dx) > 4 && Math.abs(g.dx) > Math.abs(g.dy) * 1.1;
        },
        onPanResponderTerminationRequest: () => false,
        onPanResponderGrant: (_evt, g) => {
          measuredRef.current = false;
          onScratchingRef.current?.(true);
          boxRef.current?.measureInWindow((wx, wy) => {
            originRef.current = { x: wx, y: wy };
            measuredRef.current = true;
            const sx = g.x0 - wx;
            const sy = g.y0 - wy;
            const mx = g.moveX - wx;
            const my = g.moveY - wy;
            currentPathRef.current = `M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${mx.toFixed(1)} ${my.toFixed(1)}`;
            markBucket(sx);
            markBucket(mx);
            setPaths((prev) => [...prev, currentPathRef.current]);
          });
        },
        onPanResponderMove: (_evt, g) => {
          if (revealedRef.current || !measuredRef.current) return;
          const x = g.moveX - originRef.current.x;
          const y = g.moveY - originRef.current.y;
          currentPathRef.current += ` L ${x.toFixed(1)} ${y.toFixed(1)}`;
          const next = currentPathRef.current;
          markBucket(x);
          setPaths((prev) => {
            if (prev.length === 0) return [next];
            const copy = prev.slice();
            copy[copy.length - 1] = next;
            return copy;
          });
        },
        onPanResponderRelease: () => {
          measuredRef.current = false;
          onScratchingRef.current?.(false);
        },
        onPanResponderTerminate: () => {
          measuredRef.current = false;
          onScratchingRef.current?.(false);
        },
      }),
    [],
  );

  return (
    <View
      ref={boxRef}
      style={styles.wrap}
      onLayout={(e) => {
        const { width, height } = e.nativeEvent.layout;
        if (Math.abs(width - size.width) > 1 || Math.abs(height - size.height) > 1) {
          setSize({ width, height });
        }
      }}
      {...(revealed ? {} : panResponder.panHandlers)}
    >
      <Text style={styles.text}>{text}</Text>
      {!revealed && size.width > 0 && size.height > 0 ? (
        <View style={styles.overlay} pointerEvents="none">
          <Svg width={size.width} height={size.height}>
            <Defs>
              <LinearGradient id={gradId} x1="0" y1="0" x2="1" y2="1">
                <Stop offset="0%" stopColor="#CCD4D0" />
                <Stop offset="28%" stopColor="#E3E9E6" />
                <Stop offset="52%" stopColor="#B8C2BD" />
                <Stop offset="78%" stopColor="#DCE3DF" />
                <Stop offset="100%" stopColor="#C1CBC6" />
              </LinearGradient>
              <Pattern
                id={patId}
                width="10"
                height="10"
                patternUnits="userSpaceOnUse"
                patternTransform="rotate(35)"
              >
                <Rect x="0" y="0" width="5" height="10" fill="rgba(255,255,255,0.16)" />
                <Rect x="5" y="0" width="5" height="10" fill="rgba(22,48,39,0.05)" />
              </Pattern>
              <Mask id={maskId}>
                <Rect x="0" y="0" width={size.width} height={size.height} fill="white" />
                {paths.map((d, idx) => (
                  <Path
                    key={idx}
                    d={d}
                    stroke="black"
                    strokeWidth={BRUSH_SIZE}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    fill="none"
                  />
                ))}
              </Mask>
            </Defs>
            <Rect
              x="0"
              y="0"
              width={size.width}
              height={size.height}
              rx={6}
              ry={6}
              fill={`url(#${gradId})`}
              mask={`url(#${maskId})`}
            />
            <Rect
              x="0"
              y="0"
              width={size.width}
              height={size.height}
              rx={6}
              ry={6}
              fill={`url(#${patId})`}
              mask={`url(#${maskId})`}
            />
            <Rect
              x="0.5"
              y="0.5"
              width={Math.max(0, size.width - 1)}
              height={Math.max(0, size.height - 1)}
              rx={6}
              ry={6}
              fill="none"
              stroke="#B2BDB7"
              strokeWidth={1}
              mask={`url(#${maskId})`}
            />
          </Svg>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    marginTop: 4,
    minHeight: 28,
    paddingHorizontal: 6,
    paddingVertical: 3,
    justifyContent: 'center',
    overflow: 'hidden',
    borderRadius: 6,
  },
  text: {
    color: colors.mist,
    fontSize: 14,
    lineHeight: 20,
  },
  overlay: {
    position: 'absolute',
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
  },
});
