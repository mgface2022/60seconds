# 书架：一个 App 装多本书

## 目标

打开 App 先看到书架，每本书是一套独立课程（现有的 60s 短文、雅思词汇阅读写作分册），点进去就是原来的首页 / 课文页 / 复习页。以后加新书只需放一个目录、在书目里加一行。

## 决定

- 沿用包名 `app.sixtyseconds`，覆盖安装 60s，保留 60s 的学习进度；桌面名称改为「书架」。旧的雅思词汇 App（`app.ieltsvocab`）进度不迁移，可卸载。
- 代码以 ieltsLearning 最新版本为准（课文页 tab 过滤、词表逐行渲染、首页元信息），去掉写死的书名。

## 内容结构

```
assets/books/
  index.json              # 书目：顺序、id、书名、副标题
  sixty/articles.json     # 课文数据，音频路径为 assets/books/sixty/audio/...
  sixty/audio/
  ielts/articles.json
  ielts/audio/
```

`src/books.ts` 读取 `index.json`，并用静态 `import` 挂上每本书的 `articles.json`（Metro 不支持动态 require）。

## 页面

- `shelf`：书架。顶部「接着听」卡片（最近打开的书 + 上次那篇），下面是书卡片：书名、副标题、课数、已学进度条。
- `home` / `article` / `review`：在路由里带上 `bookId`，页面通过 props 拿到当前书的课文列表。首页左上角「书架」返回。
- 安卓返回键：课文 / 复习 → 本书首页 → 书架 → 退出。

## 存储

- 每本书：`book.<id>.learned`、`book.<id>.favorites`、`book.<id>.lastId`。
- 全局：`shelf.lastBook`（书架「接着听」）、`shelf.lastArticle`（值为 `<bookId>/<articleId>`，供桌面小组件跟随）、`sixty.loop`（循环次数，不变）。
- 迁移：首次启动时若存在旧键 `sixty.learned` / `sixty.favorites` / `sixty.lastId`，搬到 `book.sixty.*` 后删除旧键。

## 安卓小组件

- `scripts/sync-android-audio.js` 把每本书的音频复制到 `android/app/src/main/assets/books/<id>/audio/`，并生成合并目录 `articles.json`（每条带 `bookId`、`bookTitle`，id 为 `<bookId>/<articleId>`）。
- 小组件跟随 `shelf.lastArticle`；上一篇 / 下一篇只在当前这本书内循环；通知文案显示书名。

## 不做

- 按书下载 / 删除内容（安装包增加约 85MB，书多了再考虑）。
- 跨书搜索、跨书复习。
