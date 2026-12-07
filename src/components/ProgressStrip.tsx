import { StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { colors } from '../theme';

type Props = {
  done: number;
  total: number;
  style?: StyleProp<ViewStyle>;
};

export function ProgressStrip({ done, total, style }: Props) {
  const percent = total > 0 ? Math.round((done / total) * 100) : 0;
  return (
    <View style={style}>
      <View style={styles.track}>
        <View style={[styles.fill, { width: `${percent}%` }]} />
      </View>
      <Text style={styles.label}>
        已学 {done} / {total}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  track: {
    height: 8,
    borderRadius: 99,
    backgroundColor: colors.line,
    overflow: 'hidden',
  },
  fill: {
    height: 8,
    borderRadius: 99,
    backgroundColor: colors.second,
  },
  label: {
    marginTop: 6,
    color: colors.mist,
    fontSize: 13,
    fontVariant: ['tabular-nums'],
  },
});
