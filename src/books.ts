import index from '../assets/books/index.json';
import sixty from '../assets/books/sixty/articles.json';
import ielts from '../assets/books/ielts/articles.json';
import english90 from '../assets/books/english90/articles.json';
import core3k from '../assets/books/core3k/articles.json';
import core3k_review from '../assets/books/core3k_review/articles.json';
import type { Article, Book } from './types';

// Metro 只支持静态 import：新增一本书时在这里挂上它的 articles.json，并在 index.json 里登记
const ARTICLES: Record<string, unknown> = { sixty, ielts, english90, core3k, core3k_review };

type BookMeta = Omit<Book, 'articles'>;

const books: Book[] = (index as { books: BookMeta[] }).books.map((meta) => ({
  ...meta,
  articles: (ARTICLES[meta.id] as { articles: Article[] }).articles,
}));

export function loadBooks(): Book[] {
  return books;
}

export function findBook(id: string): Book | undefined {
  return books.find((item) => item.id === id);
}

export function findArticle(book: Book, id: string): Article | undefined {
  return book.articles.find((item) => item.id === id);
}
