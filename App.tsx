import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import {
  BackHandler,
  Platform,
  SafeAreaView,
  StatusBar as RNStatusBar,
  StyleSheet,
} from 'react-native';
import { ArticleScreen } from './src/screens/ArticleScreen';
import { HomeScreen } from './src/screens/HomeScreen';
import { ReviewScreen } from './src/screens/ReviewScreen';
import { ShelfScreen } from './src/screens/ShelfScreen';
import { findArticle, findBook, loadBooks } from './src/books';
import { player } from './src/player';
import {
  loadFavorites,
  loadLastBook,
  loadLastId,
  loadLearned,
  loadLoopCount,
  migrateLegacy,
  saveFavorites,
  saveLastId,
  saveLearned,
} from './src/storage';
import { colors } from './src/theme';
import type { Article, Book, Route } from './src/types';

type ByBook<T> = Record<string, T>;

const books = loadBooks();

export default function App() {
  const [route, setRoute] = useState<Route>({ name: 'shelf' });
  const [learned, setLearned] = useState<ByBook<Set<string>>>({});
  const [favorites, setFavorites] = useState<ByBook<Set<string>>>({});
  const [lastIds, setLastIds] = useState<ByBook<string | null>>({});
  const [lastBookId, setLastBookId] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      await migrateLegacy();
      const nextLearned: ByBook<Set<string>> = {};
      const nextFavorites: ByBook<Set<string>> = {};
      const nextLastIds: ByBook<string | null> = {};
      for (const book of books) {
        nextLearned[book.id] = await loadLearned(book.id);
        nextFavorites[book.id] = await loadFavorites(book.id);
        nextLastIds[book.id] = await loadLastId(book.id);
      }
      setLearned(nextLearned);
      setFavorites(nextFavorites);
      setLastIds(nextLastIds);
      setLastBookId(await loadLastBook());
      // 恢复上次选择的正文循环次数
      player.setLoop(await loadLoopCount());
    })();
  }, []);

  useEffect(() => {
    // 文章页/复习页 → 本书首页 → 书架 → 退出 App
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (route.name === 'article') {
        setRoute(
          route.from === 'review'
            ? { name: 'review', bookId: route.bookId }
            : { name: 'home', bookId: route.bookId },
        );
        return true;
      }
      if (route.name === 'review') {
        setRoute({ name: 'home', bookId: route.bookId });
        return true;
      }
      if (route.name === 'home') {
        setRoute({ name: 'shelf' });
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [route]);

  const book = route.name === 'shelf' ? undefined : findBook(route.bookId);

  useEffect(() => {
    if (book) player.setBrand(book.title);
  }, [book]);

  const openArticle = (target: Book, article: Article) => {
    setRoute({ name: 'article', bookId: target.id, id: article.id, from: 'home' });
    setLastIds((prev) => ({ ...prev, [target.id]: article.id }));
    setLastBookId(target.id);
    void saveLastId(target.id, article.id);
  };

  const toggleIn = (
    bookId: string,
    id: string,
    state: ByBook<Set<string>>,
    setState: (next: ByBook<Set<string>>) => void,
    save: (bookId: string, ids: Set<string>) => Promise<void>,
  ) => {
    const next = new Set(state[bookId]);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setState({ ...state, [bookId]: next });
    void save(bookId, next);
  };

  const favoriteCounts: ByBook<number> = {};
  for (const item of books) favoriteCounts[item.id] = favorites[item.id]?.size ?? 0;

  const renderBook = (current: Book) => {
    const bookLearned = learned[current.id] ?? new Set<string>();
    const bookFavorites = favorites[current.id] ?? new Set<string>();
    const toggleFavorite = (id: string) =>
      toggleIn(current.id, id, favorites, setFavorites, saveFavorites);
    const article = route.name === 'article' ? findArticle(current, route.id) : undefined;

    if (route.name === 'review') {
      return (
        <ReviewScreen
          bookId={current.id}
          bookTitle={current.title}
          articles={current.articles}
          favorites={bookFavorites}
          onBack={() => setRoute({ name: 'home', bookId: current.id })}
          onToggleFavorite={toggleFavorite}
          onOpenArticle={(articleId, highlight) => {
            setRoute({
              name: 'article',
              bookId: current.id,
              id: articleId,
              highlight,
              from: 'review',
            });
          }}
        />
      );
    }
    if (article) {
      return (
        <ArticleScreen
          article={article}
          learned={bookLearned.has(article.id)}
          favorites={bookFavorites}
          highlight={route.name === 'article' ? route.highlight : undefined}
          onBack={() => {
            // 返回不打断播放，音频继续在后台放，可从通知栏控制
            setRoute(
              route.name === 'article' && route.from === 'review'
                ? { name: 'review', bookId: current.id }
                : { name: 'home', bookId: current.id },
            );
          }}
          onToggleLearned={() =>
            toggleIn(current.id, article.id, learned, setLearned, saveLearned)
          }
          onToggleFavorite={toggleFavorite}
        />
      );
    }
    return (
      <HomeScreen
        book={current}
        learned={bookLearned}
        lastId={lastIds[current.id] ?? null}
        favoriteCount={bookFavorites.size}
        onBack={() => setRoute({ name: 'shelf' })}
        onOpen={(target) => openArticle(current, target)}
        onOpenReview={() => setRoute({ name: 'review', bookId: current.id })}
      />
    );
  };

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar style="dark" />
      {book ? (
        renderBook(book)
      ) : (
        <ShelfScreen
          books={books}
          learned={learned}
          favoriteCounts={favoriteCounts}
          lastBookId={lastBookId}
          lastIds={lastIds}
          onOpenBook={(target) => setRoute({ name: 'home', bookId: target.id })}
          onContinue={openArticle}
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.blotter,
    paddingTop: Platform.OS === 'android' ? RNStatusBar.currentHeight ?? 0 : 0,
  },
});
