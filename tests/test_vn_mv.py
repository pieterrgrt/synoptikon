"""VN (Công báo) en MV (grondwet): importers zonder netwerk, registerregels en citeerregels (#317)."""
from synoptikon.importers import bronnen_wereld, congbao, mv_grondwet, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

VN = """CÔNG BÁO/Số 1243 + 1244/Ngày 28-12-2015
3
Phần thứ nhất
QUY ĐỊNH CHUNG
Chương I
NHỮNG QUY ĐỊNH CHUNG
Điều 1. Phạm vi điều chỉnh
Bộ luật này quy định địa vị pháp lý, chuẩn mực pháp lý về cách ứng xử của cá
nhân, pháp nhân.
Điều 2. Công nhận, tôn trọng, bảo vệ và bảo đảm
quyền dân sự
1. Ở nước Cộng hòa xã hội chủ nghĩa Việt Nam, các quyền dân sự được công nhận.
2. Quyền dân sự chỉ có thể bị hạn chế theo quy định tại
Điều 9 của Bộ luật này.
Điều 3
Tekst zonder opschrift.
Bộ luật này được Quốc hội thông qua.
Điều 4. Van een ander stuk
niet van deze wet.
"""

MV = [
    "CHAPTER I", "1. Name of the Constitution ......... 1", "", "                  CHAPTER I", "          STATE AND CITIZENS", "",
    "Constitution                1.     This is the Constitution.", "",
    "Republic of the", "Maldives                    2.     (a) The Maldives is a republic as set out in article",
    "                                   (b) of this chapter.", "                                                 3", "                                   (b) It is unitary.",
    "Powers                      3. All powers are vested", "                                    in the citizens.", "SCHEDULE 1", "Oath",
]


def test_congbao_artikelen():
    a = congbao.parse(VN.encode(), "luat-so-91-2015-qh13-18397").artikelen
    assert [x.nummer for x in a] == ["1", "2", "3"]
    assert a[0].pad == "Phần thứ nhất QUY ĐỊNH CHUNG › Chương I NHỮNG QUY ĐỊNH CHUNG"
    assert a[0].tekst.endswith("của cá nhân, pháp nhân.")
    assert a[1].opschrift == "Công nhận, tôn trọng, bảo vệ và bảo đảm quyền dân sự"
    assert "\n\n2. Quyền" in a[1].tekst and a[1].tekst.endswith("Điều 9 của Bộ luật này.")
    assert a[2].opschrift is None and a[2].tekst == "Tekst zonder opschrift."


def test_grondwet_maldiven_met_kantlijn():
    a = mv_grondwet.artikelen(MV)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Constitution"), ("2", "Republic of the Maldives"), ("3", "Powers")]
    assert a[1].pad == "CHAPTER I STATE AND CITIZENS"
    assert a[1].tekst == "(a) The Maldives is a republic as set out in article (b) of this chapter.\n\n(b) It is unitary."
    assert a[2].tekst == "All powers are vested in the citizens."


def test_grondwet_maldiven_tussenkop_en_zwevende_regel():
    """#432: art. 74/75 (het einde van de kopregel staat een halve regel te hoog) en de kopjes na art. 166 en 219."""
    a = mv_grondwet.artikelen([
        "CHAPTER I", "", "                  CHAPTER I", "", "          COMMISSIONS", "", "          JUDICIAL SERVICE COMMISSION", "",
        "Oath of office              1.     Members take the oath.", "",
        "Function of                                                        s should be guided in",
        "members                     2.     Members of the People’s Majli",
        "                                   their actions by public welfare.", "", "          ELECTIONS COMMISSION", "",
        "Commission                  3.     There shall be a Commission.",
    ])
    assert [(x.opschrift, x.tekst) for x in a] == [
        ("Oath of office", "Members take the oath."),
        ("Function of members", "Members of the People’s Majlis should be guided in their actions by public welfare."),
        ("Commission", "There shall be a Commission.")]
    assert [x.pad for x in a] == ["CHAPTER I COMMISSIONS › JUDICIAL SERVICE COMMISSION"] * 2 + ["CHAPTER I COMMISSIONS › ELECTIONS COMMISSION"]


def test_register_bron_inventaris_en_citeerregel():
    for code, aantal in (("VN", 6), ("MV", 1)):
        assert len([w for w in register.WETTEN if w.stelsel == code]) == aantal
        assert any(b.stelsel == code for b in gegevensbronnen.BRONNEN)
        assert bronnen_wereld.status(bronnen_wereld.per_code()[code]) == "importer"
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("Điều 9 BLTTDS")] == [("VN", "BLTTDS", "9")]


def test_bladkop_met_paginanummer_valt_weg():
    regels = ["Điều 1. Giáo dục", "Nhà nước", "14 CÔNG BÁO/Số 1243 + 1244/Ngày 28-12-2015", "không thu học phí."]
    assert congbao.artikelen(regels)[0].tekst == "Nhà nước không thu học phí."
