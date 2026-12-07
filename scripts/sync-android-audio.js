const fs = require('fs');
const path = require('path');

function copyDir(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const ent of fs.readdirSync(src, { withFileTypes: true })) {
    const from = path.join(src, ent.name);
    const to = path.join(dest, ent.name);
    if (ent.isDirectory()) copyDir(from, to);
    else fs.copyFileSync(from, to);
  }
}

function fail(...msg) {
  console.error(...msg);
  process.exit(1);
}

const root = path.join(__dirname, '..');
const booksSrc = path.join(root, 'assets', 'books');
const assetsDir = path.join(root, 'android', 'app', 'src', 'main', 'assets');
const booksDest = path.join(assetsDir, 'books');

const indexPath = path.join(booksSrc, 'index.json');
if (!fs.existsSync(indexPath)) fail('missing', indexPath);
const { books } = JSON.parse(fs.readFileSync(indexPath, 'utf8'));

// 音频：原生 MediaPlayer（桌面小组件后台播放）和 JS 端 expo-audio 都从 books/<id>/audio 读
fs.rmSync(booksDest, { recursive: true, force: true });
// 合并目录：桌面小组件需要在原生侧知道每本书的文章顺序、标题和音频路径
const catalog = [];
for (const book of books) {
  const audioSrc = path.join(booksSrc, book.id, 'audio');
  const dataSrc = path.join(booksSrc, book.id, 'articles.json');
  if (!fs.existsSync(audioSrc)) fail('missing', audioSrc);
  if (!fs.existsSync(dataSrc)) fail('missing', dataSrc);
  copyDir(audioSrc, path.join(booksDest, book.id, 'audio'));
  for (const article of JSON.parse(fs.readFileSync(dataSrc, 'utf8')).articles) {
    catalog.push({
      id: `${book.id}/${article.id}`,
      bookId: book.id,
      bookTitle: book.title,
      number: article.number,
      title: article.title,
      bodyAudio: article.bodyAudio,
    });
  }
}

fs.mkdirSync(assetsDir, { recursive: true });
fs.rmSync(path.join(assetsDir, 'audio'), { recursive: true, force: true });
fs.writeFileSync(path.join(assetsDir, 'articles.json'), JSON.stringify({ articles: catalog }));

console.log(`synced android assets: ${books.length} books, ${catalog.length} articles`);
