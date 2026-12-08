export type VocabItem = {
  en: string;
  pos: string | null;
  lemma: string | null;
  zh: string;
  audio: string;
};

export type ChunkItem = {
  en: string;
  zh: string;
  audio: string;
};

export type Sentence = {
  text: string;
  /** 可选行内译文（如核心词表将译文合并到听读中显示） */
  zh?: string;
  /** 句子在正文音频中的开始时间（毫秒） */
  start: number;
  /** 句子在正文音频中的结束时间（毫秒） */
  end: number;
};

export type Article = {
  id: string;
  number: number;
  title: string;
  body: string;
  translation: string;
  bodyAudio: string;
  sentences?: Sentence[];
  /** 可选词块听读内容：当本书支持词汇/词块各自独立听读时提供 */
  chunksBody?: string;
  chunksAudio?: string;
  chunksSentences?: Sentence[];
  vocab: VocabItem[];
  chunks: ChunkItem[];
};

export type Book = {
  id: string;
  title: string;
  subtitle: string;
  articles: Article[];
};

export type Route =
  | { name: 'shelf' }
  | { name: 'home'; bookId: string }
  | {
      name: 'article';
      bookId: string;
      id: string;
      highlight?: string;
      from?: 'home' | 'review';
    }
  | { name: 'review'; bookId: string };
