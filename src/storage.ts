import AsyncStorage from '@react-native-async-storage/async-storage';

const LOOP_KEY = 'sixty.loop';
const LAST_BOOK_KEY = 'shelf.lastBook';
/** 值为 `<bookId>/<articleId>`；桌面小组件（WidgetState.kt）读这个键跟随 App */
const LAST_ARTICLE_KEY = 'shelf.lastArticle';

const bookKey = (bookId: string, name: 'learned' | 'favorites' | 'lastId') =>
  `book.${bookId}.${name}`;

/** 书架之前只有 60s 一本书，旧进度存在这些键里 */
const LEGACY_BOOK = 'sixty';
const LEGACY_KEYS = {
  learned: 'sixty.learned',
  favorites: 'sixty.favorites',
  lastId: 'sixty.lastId',
} as const;

export async function migrateLegacy(): Promise<void> {
  const names = Object.keys(LEGACY_KEYS) as (keyof typeof LEGACY_KEYS)[];
  const legacy = await AsyncStorage.multiGet(names.map((name) => LEGACY_KEYS[name]));
  const pairs: [string, string][] = [];
  legacy.forEach(([, value], i) => {
    if (value != null) pairs.push([bookKey(LEGACY_BOOK, names[i]), value]);
  });
  if (pairs.length === 0) return;
  const lastId = legacy[names.indexOf('lastId')][1];
  if (lastId) {
    pairs.push([LAST_BOOK_KEY, LEGACY_BOOK], [LAST_ARTICLE_KEY, `${LEGACY_BOOK}/${lastId}`]);
  }
  await AsyncStorage.multiSet(pairs);
  await AsyncStorage.multiRemove(Object.values(LEGACY_KEYS));
}

async function loadSet(key: string): Promise<Set<string>> {
  const raw = await AsyncStorage.getItem(key);
  if (!raw) return new Set();
  try {
    return new Set(JSON.parse(raw) as string[]);
  } catch {
    return new Set();
  }
}

export async function loadLearned(bookId: string): Promise<Set<string>> {
  return loadSet(bookKey(bookId, 'learned'));
}

export async function saveLearned(bookId: string, ids: Set<string>): Promise<void> {
  await AsyncStorage.setItem(bookKey(bookId, 'learned'), JSON.stringify([...ids]));
}

export async function loadFavorites(bookId: string): Promise<Set<string>> {
  return loadSet(bookKey(bookId, 'favorites'));
}

export async function saveFavorites(bookId: string, ids: Set<string>): Promise<void> {
  await AsyncStorage.setItem(bookKey(bookId, 'favorites'), JSON.stringify([...ids]));
}

export async function loadLastId(bookId: string): Promise<string | null> {
  return AsyncStorage.getItem(bookKey(bookId, 'lastId'));
}

export async function saveLastId(bookId: string, id: string): Promise<void> {
  await AsyncStorage.multiSet([
    [bookKey(bookId, 'lastId'), id],
    [LAST_BOOK_KEY, bookId],
    [LAST_ARTICLE_KEY, `${bookId}/${id}`],
  ]);
}

export async function loadLastBook(): Promise<string | null> {
  return AsyncStorage.getItem(LAST_BOOK_KEY);
}

/** 正文循环播放次数（1 = 不循环） */
export async function loadLoopCount(): Promise<number> {
  const raw = await AsyncStorage.getItem(LOOP_KEY);
  const n = raw ? Number(raw) : 1;
  return Number.isFinite(n) && n >= 1 ? n : 1;
}

export async function saveLoopCount(n: number): Promise<void> {
  await AsyncStorage.setItem(LOOP_KEY, String(n));
}
