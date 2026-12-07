import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { numberLabel } from '../articles';
import { findArticle } from '../books';
import { ProgressStrip } from '../components/ProgressStrip';
import { colors, space } from '../theme';
import type { Article, Book } from '../types';

type Props = {
  books: Book[];
  learned: Record<string, Set<string>>;
  favoriteCounts: Record<string, number>;
  lastBookId: string | null;
  lastIds: Record<string, string | null>;
  onOpenBook: (book: Book) => void;
  onContinue: (book: Book, article: Article) => void;
};

export function ShelfScreen({
  books,
  learned,
  favoriteCounts,
  lastBookId,
  lastIds,
  onOpenBook,
  onContinue,
}: Props) {
  const lastBook = books.find((item) => item.id === lastBookId);
  const lastId = lastBook ? lastIds[lastBook.id] : null;
  const lastArticle = lastBook && lastId ? findArticle(lastBook, lastId) : undefined;

  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content}>
      <Text style={styles.brand}>书架</Text>
      <Text style={styles.tagline}>想学哪本点哪本，进度各自保存。</Text>

      {lastBook && lastArticle ? (
        <Pressable
          onPress={() => onContinue(lastBook, lastArticle)}
          style={({ pressed }) => [styles.continue, pressed && styles.pressed]}
        >
          <Text style={styles.continueKicker}>接着听 · {lastBook.title}</Text>
          <Text style={styles.continueTitle} numberOfLines={1}>
            {numberLabel(lastArticle.number)}  {lastArticle.title}
          </Text>
        </Pressable>
      ) : null}

      <View style={styles.grid}>
        {books.map((book, index) => {
          const done = book.articles.filter((item) => learned[book.id]?.has(item.id)).length;
          const favorites = favoriteCounts[book.id] ?? 0;
          return (
            <Pressable
              key={book.id}
              onPress={() => onOpenBook(book)}
              style={({ pressed }) => [styles.book, pressed && styles.pressed]}
            >
              <Text style={styles.num}>{numberLabel(index + 1)}</Text>
              <Text style={styles.title} numberOfLines={1}>
                {book.title}
              </Text>
              <Text style={styles.subtitle} numberOfLines={2}>
                {book.subtitle}
              </Text>
              <Text style={styles.meta}>
                {[`${book.articles.length} 课`, favorites > 0 ? `★ ${favorites}` : null]
                  .filter(Boolean)
                  .join(' · ')}
              </Text>
              <ProgressStrip done={done} total={book.articles.length} style={styles.strip} />
            </Pressable>
          );
        })}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.blotter },
  content: { paddingHorizontal: space.lg, paddingTop: space.md, paddingBottom: 40 },
  brand: {
    color: colors.ink,
    fontSize: 36,
    fontWeight: '800',
    letterSpacing: 0,
  },
  tagline: {
    marginTop: 4,
    color: colors.mist,
    fontSize: 15,
    lineHeight: 22,
  },
  continue: {
    marginTop: 16,
    padding: 14,
    backgroundColor: colors.ink,
    borderRadius: 16,
  },
  continueKicker: {
    color: colors.second,
    fontSize: 12,
    fontWeight: '700',
    letterSpacing: 0.6,
  },
  continueTitle: {
    marginTop: 4,
    color: colors.white,
    fontSize: 17,
    fontWeight: '700',
  },
  // 卡片最小 280 宽：手机单列，平板 / 折叠屏展开自动两列及以上
  grid: {
    marginTop: 14,
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 10,
  },
  book: {
    flexGrow: 1,
    flexBasis: 280,
    padding: 14,
    backgroundColor: colors.card,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.line,
  },
  num: {
    color: colors.second,
    fontSize: 16,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  title: {
    marginTop: 6,
    color: colors.ink,
    fontSize: 22,
    fontWeight: '800',
  },
  subtitle: {
    marginTop: 4,
    color: colors.mist,
    fontSize: 14,
    lineHeight: 20,
  },
  meta: { marginTop: 10, color: colors.mist, fontSize: 13 },
  strip: { marginTop: 10 },
  pressed: { opacity: 0.72 },
});
