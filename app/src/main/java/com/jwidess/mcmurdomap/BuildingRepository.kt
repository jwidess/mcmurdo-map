package com.jwidess.mcmurdomap

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.InputStreamReader

data class SyncInfo(
    val lastSyncedFormatted: String = "Offline Packaged",
    val sourceUrl: String = "https://www.mcmurdo.usap.gov/map/",
    val totalPhotos: Int = 0,
    val totalDocs: Int = 0
)

object BuildingRepository {

    private var buildings: List<Building> = emptyList()
    private val buildingsById = mutableMapOf<String, Building>()
    private val mapElementIds = mutableSetOf<String>()
    private var cachedSyncInfo: SyncInfo? = null

    // Tag and alias dictionary for station search (Item 4)
    private val aliases = mapOf(
        "galley" to listOf("B155", "B076", "B107", "B108"),
        "dining" to listOf("B155", "B076", "B107", "B108"),
        "cafeteria" to listOf("B155", "B076", "B107"),
        "food" to listOf("B155", "B076", "B107", "B108"),
        "smoke" to listOf("B700", "B701", "B702"),
        "smoking" to listOf("B700", "B701", "B702"),
        "smoker" to listOf("B700", "B701", "B702"),
        "cigarette" to listOf("B700", "B701", "B702"),
        "coffee" to listOf("B076"),
        "southern exposure" to listOf("B107"),
        "bar" to listOf("B108", "B107"),
        "pub" to listOf("B108", "B107"),
        "club" to listOf("B108", "B107"),
        "store" to listOf("B155"),
        "px" to listOf("B155"),
        "barber" to listOf("B155"),
        "haircut" to listOf("B155"),
        "post office" to listOf("B140"),
        "radio" to listOf("B155"),
        "highway 1" to listOf("B155"),
        "highway one" to listOf("B155"),
        "core" to listOf("B155"),
        "gym" to listOf("B075", "B078", "B155"),
        "fitness" to listOf("B075", "B078", "B155"),
        "workout" to listOf("B075", "B078", "B155"),
        "gerbil" to listOf("B075"),
        "gerbil gym" to listOf("B075"),
        "aerobics" to listOf("B078"),
        "bowling" to listOf("B063"),
        "climbing" to listOf("B075"),
        "crary" to listOf("B001"),
        "csec" to listOf("B001", "B002"),
        "science" to listOf("B001", "B004", "B144", "B146", "B160", "B162", "B164", "B170"),
        "aquarium" to listOf("B001"),
        "lab" to listOf("B001", "B144", "B146"),
        "library" to listOf("B001"),
        "bfc" to listOf("B160", "B073", "B162"),
        "fto" to listOf("B138", "B139"),
        "fstp" to listOf("B138", "B139"),
        "ehs" to listOf("B192"),
        "safety" to listOf("B192", "B138", "B139"),
        "hazmat" to listOf("B170", "HAZ3"),
        "medical" to listOf("B142", "B085", "B182"),
        "clinic" to listOf("B142"),
        "hospital" to listOf("B142"),
        "doctor" to listOf("B142"),
        "ambulance" to listOf("B142", "B182"),
        "hyperbaric" to listOf("B085"),
        "chamber" to listOf("B085"),
        "fire" to listOf("B182", "B151"),
        "firehouse" to listOf("B182"),
        "macops" to listOf("B165"),
        "mac ops" to listOf("B165"),
        "comms" to listOf("B165", "B159", "B070"),
        "communications" to listOf("B165", "B159", "B070"),
        "pax" to listOf("B036"),
        "helo" to listOf("B036", "B129"),
        "dorm" to listOf("B155", "B166", "B188", "B201", "B202", "B206", "B207", "B208", "B209", "B210", "B211", "B305"),
        "dorms" to listOf("B155", "B166", "B188", "B201", "B202", "B206", "B207", "B208", "B209", "B210", "B211", "B305"),
        "dormitory" to listOf("B155", "B166", "B188", "B201", "B202", "B206", "B207", "B208", "B209", "B210", "B211", "B305"),
        "housing" to listOf("B155", "B166", "B188", "B201", "B202", "B206", "B207", "B208", "B209", "B210", "B211", "B305"),
        "carp" to listOf("B161", "B191", "B191B", "B191C"),
        "carp shop" to listOf("B161", "B191", "B191B", "B191C"),
        "carpenter" to listOf("B161", "B191", "B191B", "B191C"),
        "wood shop" to listOf("B161", "B191", "B191B", "B191C"),
        "water" to listOf("B198"),
        "wwtp" to listOf("B199", "B200"),
        "snoopy" to listOf("SNOOPY_POLE"),
        "webcam" to listOf("SNOOPY_POLE"),
        "discovery" to listOf("DISCOVERY_HUT"),
        "hut" to listOf("DISCOVERY_HUT"),
        "scott base" to listOf("SCOTT_BASE"),
        "scott" to listOf("SCOTT_BASE"),
        "kiwi" to listOf("SCOTT_BASE"),
        "new zealand" to listOf("SCOTT_BASE"),
        "nz" to listOf("SCOTT_BASE"),
        "turbine" to listOf("TURBINES"),
        "turbines" to listOf("TURBINES"),
        "wind" to listOf("TURBINES"),
        "balloon" to listOf("BALLOON_PAD"),
        "radome" to listOf("RADOME"),
        "satellite" to listOf("RADOME"),
        "dj" to listOf("DERELICT_JUNCTION")
    )

    fun init(context: Context) {
        if (buildings.isNotEmpty()) return

        try {
            context.assets.open("assets/json/mcm-map-data.json").use { stream ->
                val reader = InputStreamReader(stream, Charsets.UTF_8)
                val jsonText = reader.readText()
                val array = JSONArray(jsonText)
                val list = mutableListOf<Building>()

                for (i in 0 until array.length()) {
                    val obj = array.getJSONObject(i)
                    val id = obj.optString("id", "").trim()
                    if (id.isEmpty()) continue

                    val name = obj.optString("name", "")
                    val photo = if (obj.has("photo") && !obj.isNull("photo")) obj.getString("photo") else null
                    val rawDesc = if (obj.has("description") && !obj.isNull("description")) obj.getString("description") else null
                    val desc = cleanDescription(rawDesc)
                    val construction = if (obj.has("construction") && !obj.isNull("construction")) obj.getString("construction") else null
                    val occupancy = if (obj.has("occupancy") && !obj.isNull("occupancy")) obj.getString("occupancy") else null
                    val infoSheet = if (obj.has("info_sheet") && !obj.isNull("info_sheet")) obj.getString("info_sheet") else null

                    val aedsList = mutableListOf<String>()
                    val aedsArray = obj.optJSONArray("aeds")
                    if (aedsArray != null) {
                        for (j in 0 until aedsArray.length()) {
                            val item = aedsArray.optString(j, "").trim()
                            if (item.isNotEmpty()) aedsList.add(item)
                        }
                    }

                    val musterList = mutableListOf<String>()
                    val musterArray = obj.optJSONArray("muster_points")
                    if (musterArray != null) {
                        for (j in 0 until musterArray.length()) {
                            val item = musterArray.optString(j, "").trim()
                            if (item.isNotEmpty()) musterList.add(item)
                        }
                    }

                    val building = Building(
                        id = id,
                        name = name,
                        photo = photo,
                        description = desc,
                        construction = construction,
                        occupancy = occupancy,
                        aeds = aedsList,
                        musterPoints = musterList,
                        infoSheet = infoSheet
                    )
                    list.add(building)
                    buildingsById[id.uppercase()] = building
                    if (id.startsWith("B", ignoreCase = true)) {
                        buildingsById[id.substring(1)] = building
                    }
                }
                buildings = list
            }
        } catch (e: Exception) {
            e.printStackTrace()
        }

        // Index SVG element IDs present so mapped facilities rank above legacy/old buildings
        try {
            context.assets.open("map_core.svg").use { stream ->
                val svgText = InputStreamReader(stream, Charsets.UTF_8).readText()
                Regex("""\bid=["']([^"']+)["']""").findAll(svgText).forEach { match ->
                    mapElementIds.add(match.groupValues[1].uppercase())
                }
            }
        } catch (_: Exception) {
        }
    }

    private val wordSplitRegex = Regex("[^a-z0-9]+")
    private val whitespaceRegex = Regex("\\s+")

    fun isOnMap(building: Building): Boolean =
        mapElementIds.isEmpty() || mapElementIds.contains(building.id.uppercase())

    private fun normalizeText(text: String): String =
        text.lowercase()
            .replace("'", "")
            .replace("\u2019", "")
            .replace(whitespaceRegex, " ")
            .trim()

    private fun containsWholePhrase(haystack: String, phrase: String): Boolean =
        Regex("(^|\\W)${Regex.escape(phrase)}(\\W|$)").containsMatchIn(haystack)

    private fun computeAliasScores(q: String, tokens: List<String>): Pair<Map<String, Int>, Map<String, Set<String>>> {
        val scores = mutableMapOf<String, Int>()
        val matchedTokensByBuilding = mutableMapOf<String, MutableSet<String>>()

        for ((aliasKey, idList) in aliases) {
            val baseScore = when {
                aliasKey == q -> 880
                containsWholePhrase(q, aliasKey) -> 740
                aliasKey.startsWith(q) -> 480
                aliasKey.split(' ').any { it.startsWith(q) } -> 450
                else -> 0
            }

            if (baseScore > 0) {
                idList.forEachIndexed { idx, rawId ->
                    val bldg = getById(rawId) ?: return@forEachIndexed
                    val key = bldg.id.uppercase()
                    scores[key] = maxOf(scores[key] ?: 0, baseScore - idx)
                }
            }

            if (tokens.size > 1) {
                tokens.forEach { token ->
                    if (aliasKey == token) {
                        idList.forEachIndexed { idx, rawId ->
                            val bldg = getById(rawId) ?: return@forEachIndexed
                            val key = bldg.id.uppercase()
                            val seen = matchedTokensByBuilding.getOrPut(key) { mutableSetOf() }
                            seen.add(token)
                            val multiTokenScore = 700 + seen.size * 90 - idx
                            scores[key] = maxOf(scores[key] ?: 0, multiTokenScore)
                        }
                    }
                }
            }
        }
        return scores to matchedTokensByBuilding
    }

    private fun cleanDescription(raw: String?): String? {
        if (raw.isNullOrBlank()) return null
        val stripped = raw.replace(Regex("<[^>]*>"), "")
            .replace(Regex("&nbsp;", RegexOption.IGNORE_CASE), " ")
            .replace(Regex("&amp;", RegexOption.IGNORE_CASE), "&")
            .replace(Regex("&lt;", RegexOption.IGNORE_CASE), "<")
            .replace(Regex("&gt;", RegexOption.IGNORE_CASE), ">")
            .replace(Regex("\\s+"), " ")
            .trim()

        if (stripped.contains("No description is available for this building or structure", ignoreCase = true)) {
            return "No official description available for this facility."
        }
        return stripped.ifEmpty { null }
    }

    fun getAll(): List<Building> = buildings

    fun getById(id: String): Building? {
        val query = id.trim().uppercase()
        return buildingsById[query]
            ?: buildingsById[if (query.startsWith("B")) query.substring(1) else "B$query"]
            ?: buildings.firstOrNull { it.id.equals(id, ignoreCase = true) }
    }

    fun search(query: String): List<Building> {
        val q = normalizeText(query)
        if (q.isEmpty()) return emptyList()

        val tokens = q.split(' ').filter { it.isNotEmpty() }
        val exactIdBuilding = getById(q)
        val qNumeric = if (q.all { it.isDigit() }) q.toIntOrNull() else null
        val (aliasScores, matchedAliasTokens) = computeAliasScores(q, tokens)

        val scored = buildings.mapNotNull { bldg ->
            val idLower = bldg.id.lowercase()
            val shortId = if (idLower.length > 1 && idLower[0] == 'b' && idLower[1].isDigit()) {
                idLower.substring(1)
            } else {
                idLower
            }
            val nameNorm = normalizeText(bldg.name)
            val nameWords = nameNorm.split(wordSplitRegex).filter { it.isNotEmpty() }
            val descNorm = bldg.description?.let { normalizeText(it) } ?: ""
            val aliasKey = bldg.id.uppercase()
            val aliasScore = aliasScores[aliasKey] ?: 0

            var best = aliasScore

            when {
                exactIdBuilding?.id == bldg.id -> best = maxOf(best, 1000)
                qNumeric != null && shortId.toIntOrNull() == qNumeric -> best = maxOf(best, 980)
                nameNorm == q -> best = maxOf(best, 950)
                nameNorm.startsWith(q) -> best = maxOf(best, 910)
                nameWords.any { it == q } -> best = maxOf(best, 850)
                nameWords.any { it.startsWith(q) } -> best = maxOf(best, 800)
                idLower.startsWith(q) || shortId.startsWith(q) -> best = maxOf(best, 760)
                nameNorm.contains(q) -> best = maxOf(best, 620)
                idLower.contains(q) -> best = maxOf(best, 440)
            }

            if (descNorm.isNotEmpty() && descNorm.contains(q)) {
                val descScore = if (containsWholePhrase(descNorm, q)) 350 else 250
                best = maxOf(best, descScore)
            }

            if (bldg.musterPoints.any { normalizeText(it).contains(q) } ||
                bldg.aeds.any { normalizeText(it).contains(q) }
            ) {
                best = maxOf(best, 200)
            }

            if (tokens.size > 1) {
                val aliasTokensForBldg = matchedAliasTokens[aliasKey] ?: emptySet()
                val allTokensMatched = tokens.all { tok ->
                    tok in aliasTokensForBldg ||
                        idLower.contains(tok) ||
                        nameNorm.contains(tok) ||
                        descNorm.contains(tok)
                }
                if (allTokensMatched) {
                    val primaryHits = tokens.count { tok ->
                        tok in aliasTokensForBldg || nameNorm.contains(tok) || idLower.contains(tok)
                    }
                    best = maxOf(best, 560 + primaryHits * 40)
                }
            }

            if (best > 0) Triple(bldg, best, isOnMap(bldg)) else null
        }

        return scored
            .sortedWith(
                compareByDescending<Triple<Building, Int, Boolean>> { it.second + if (it.third) 5 else 0 }
                    .thenByDescending { it.third }
                    .thenBy { it.first.displayName.length }
            )
            .take(15)
            .map { it.first }
    }

    // Category mapping: B221 REMOVED from dorms (Item 1)
    val categoryBuildings = mapOf(
        "aed" to emptyList(), // Populated dynamically below
        "dining" to listOf("B076", "B107", "B108", "B155"),
        "dorms" to listOf("B155", "B166", "B188", "B201", "B202", "B206", "B207", "B208", "B209", "B210", "B211", "B305"),
        "science" to listOf("B001", "B004", "B144", "B146", "B160", "B162", "B164", "B170"),
        "medical" to listOf("B085", "B142", "B182"),
        "fitness" to listOf("B075", "B078", "B155"),
        "smoking" to listOf("B700", "B701", "B702")
    )

    fun getCategoryIds(categoryKey: String): List<String> {
        return if (categoryKey == "aed") {
            buildings.filter { it.hasAeds }.map { it.id }
        } else {
            categoryBuildings[categoryKey] ?: emptyList()
        }
    }

    fun getSyncInfo(context: Context): SyncInfo {
        cachedSyncInfo?.let { return it }
        return try {
            context.assets.open("sync_metadata.json").use { stream ->
                val jsonStr = InputStreamReader(stream, "UTF-8").readText()
                val obj = JSONObject(jsonStr)
                val info = SyncInfo(
                    lastSyncedFormatted = obj.optString("last_synced_formatted", "Offline Packaged"),
                    sourceUrl = obj.optString("source_url", "https://www.mcmurdo.usap.gov/map/"),
                    totalPhotos = obj.optInt("total_photos", 0),
                    totalDocs = obj.optInt("total_documents", 0)
                )
                cachedSyncInfo = info
                info
            }
        } catch (e: Exception) {
            val fallback = SyncInfo()
            cachedSyncInfo = fallback
            fallback
        }
    }
}
