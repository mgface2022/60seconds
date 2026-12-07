package app.sixtyseconds.widget

import android.content.Context
import org.json.JSONObject

/** 小组件需要的最小文章信息 */
data class LessonArticle(
  /** `<bookId>/<articleId>`，和 App 写入的 shelf.lastArticle 同一格式 */
  val id: String,
  val bookId: String,
  val bookTitle: String,
  val number: Int,
  val title: String,
  /** 相对 android assets 根目录的路径，如 books/sixty/audio/01-The-Lost-Key/01-The-Lost-Key.mp3 */
  val audioAssetPath: String,
)

/**
 * 从打包进 APK 的 assets/articles.json 读取书架上所有书的文章目录（按书架顺序排列）。
 * 该文件由 scripts/sync-android-audio.js 根据 assets/books/ 生成，和 JS 端用的是同一份数据。
 */
object ArticleCatalog {
  @Volatile private var cache: List<LessonArticle>? = null

  fun load(context: Context): List<LessonArticle> {
    cache?.let { return it }
    val list = try {
      val json = context.assets.open("articles.json").bufferedReader().use { it.readText() }
      val arr = JSONObject(json).getJSONArray("articles")
      ArrayList<LessonArticle>(arr.length()).also { out ->
        for (i in 0 until arr.length()) {
          val o = arr.getJSONObject(i)
          out.add(
            LessonArticle(
              id = o.getString("id"),
              bookId = o.getString("bookId"),
              bookTitle = o.getString("bookTitle"),
              number = o.getInt("number"),
              title = o.getString("title"),
              audioAssetPath = o.getString("bodyAudio").removePrefix("assets/"),
            ),
          )
        }
      }
    } catch (e: Exception) {
      emptyList()
    }
    cache = list
    return list
  }

  fun indexOf(context: Context, id: String?): Int {
    if (id == null) return -1
    return load(context).indexOfFirst { it.id == id }
  }

  /** 在 index 所在的那本书内前后移动 delta 篇，首尾循环 */
  fun stepWithinBook(context: Context, index: Int, delta: Int): Int {
    val list = load(context)
    val bookId = list.getOrNull(index)?.bookId ?: return index
    val indices = list.indices.filter { list[it].bookId == bookId }
    val pos = indices.indexOf(index)
    return indices[((pos + delta) % indices.size + indices.size) % indices.size]
  }
}
