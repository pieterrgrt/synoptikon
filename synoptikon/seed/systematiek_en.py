"""Systematiek voor Engeland & Wales: rubriek › Act › Part › Chapter.

De common law kent geen codificatie: de hoofdbron is rechtspraak, de statutes
vullen aan. Deze boom ordent daarom de belangrijkste privaatrechtelijke Acts
per rechtsgebied; de rubrieken zijn een eigen indeling, de Acts en hun Parts
en Chapters komen uit de inhoudsopgaven van legislation.gov.uk (geldende
versie, stand oktober 2026), met de bereiken van de sections. Schedules zijn
weggelaten. Wat vooral op rechtspraak rust, staat per rubriek onder *Leerstukken*:
een eigen indeling met als blad de leading cases uit `leading_cases.py`.
"""

EN = [
    ('EN-CONTRACT', 'Contract en koop', '', [
        ('EN-CONTRACT-LEER', 'Leerstukken (rechtspraak)', '', [
            ('EN-CONTRACT-LEER-FORMATION', 'Formation', '', [
                ('EN-CONTRACT-LEER-FORMATION-OFFER-ACCEPTANCE', 'Offer and acceptance', '', [
                    ('EN-Z-CARLILL-CARBOLIC', 'Carlill v Carbolic Smoke Ball Co', 'zaak:[1893] 1 QB 256', []),
                    ('EN-Z-PHARMACEUTICAL-SOCIETY', 'Pharmaceutical Society of Great Britain v Boots Cash Chemists (Southern) Ltd', 'zaak:[1953] 1 QB 401', []),
                    ('EN-Z-HYDE-WRENCH', 'Hyde v Wrench', 'zaak:(1840) 49 ER 132', []),
                    ('EN-Z-DICKINSON-DODDS', 'Dickinson v Dodds', 'zaak:(1876) 2 Ch D 463', []),
                    ('EN-Z-BUTLER-MACHINE', 'Butler Machine Tool Co Ltd v Ex-Cell-O Corporation (England) Ltd', 'zaak:[1979] 1 WLR 401', []),
                    ('EN-Z-ADAMS-LINDSELL', 'Adams v Lindsell', 'zaak:(1818) 1 B & Ald 681', []),
                    ('EN-Z-ENTORES-MILES', 'Entores Ltd v Miles Far East Corporation', 'zaak:[1955] 2 QB 327', []),
                ]),
                ('EN-CONTRACT-LEER-FORMATION-OBJECTIVE-AGREEMENT', 'Objective agreement', '', [
                    ('EN-Z-SMITH-HUGHES', 'Smith v Hughes', 'zaak:(1871) LR 6 QB 597', []),
                ]),
                ('EN-CONTRACT-LEER-FORMATION-CONSIDERATION', 'Consideration', '', [
                    ('EN-Z-WILLIAMS-ROFFEY', 'Williams v Roffey Bros & Nicholls (Contractors) Ltd', 'zaak:[1991] 1 QB 1', []),
                    ('EN-Z-DUNLOP-PNEUMATIC', 'Dunlop Pneumatic Tyre Co Ltd v Selfridge & Co Ltd', 'zaak:[1915] AC 847', []),
                ]),
                ('EN-CONTRACT-LEER-FORMATION-INTENTION-CREATE', 'Intention to create legal relations', '', [
                    ('EN-Z-BALFOUR-BALFOUR', 'Balfour v Balfour', 'zaak:[1919] 2 KB 571', []),
                ]),
                ('EN-CONTRACT-LEER-FORMATION-CERTAINTY-NEGOTIATIONS', 'Certainty and negotiations', '', [
                    ('EN-Z-WALFORD-MILES', 'Walford v Miles', 'zaak:[1992] 2 AC 128', []),
                ]),
                ('EN-CONTRACT-LEER-FORMATION-CAPACITY', 'Capacity', '', [
                    ('EN-Z-NASH-INMAN', 'Nash v Inman', 'zaak:[1908] 2 KB 1', []),
                ]),
            ]),
            ('EN-CONTRACT-LEER-TERMS', 'Terms and interpretation', '', [
                ('EN-CONTRACT-LEER-TERMS-INCORPORATION', 'Incorporation', '', [
                    ('EN-Z-PARKER-SOUTH', 'Parker v South Eastern Railway Co', 'zaak:(1877) 2 CPD 416', []),
                    ('EN-Z-INTERFOTO-PICTURE', 'Interfoto Picture Library Ltd v Stiletto Visual Programmes Ltd', 'zaak:[1989] QB 433', []),
                ]),
                ('EN-CONTRACT-LEER-TERMS-INTERPRETATION', 'Interpretation', '', [
                    ('EN-Z-INVESTORS-COMPENSATION', 'Investors Compensation Scheme Ltd v West Bromwich Building Society', 'zaak:[1998] 1 WLR 896', []),
                    ('EN-Z-ARNOLD-BRITTON', 'Arnold v Britton', 'zaak:[2015] UKSC 36', []),
                    ('EN-Z-BANK-CREDIT', 'Bank of Credit and Commerce International SA v Ali', 'zaak:[2001] UKHL 8', []),
                ]),
                ('EN-CONTRACT-LEER-TERMS-IMPLIED-TERMS', 'Implied terms and good faith', '', [
                    ('EN-Z-MARKS-SPENCER', 'Marks and Spencer plc v BNP Paribas Securities Services Trust Co (Jersey) Ltd', 'zaak:[2015] UKSC 72', []),
                    ('EN-Z-YAM-SENG', 'Yam Seng Pte Ltd v International Trade Corporation Ltd', 'zaak:[2013] EWHC 111 (QB)', []),
                ]),
                ('EN-CONTRACT-LEER-TERMS-EXCLUSION-CLAUSES', 'Exclusion clauses', '', [
                    ('EN-Z-PHOTO-PRODUCTION', 'Photo Production Ltd v Securicor Transport Ltd', 'zaak:[1980] AC 827', []),
                ]),
            ]),
            ('EN-CONTRACT-LEER-VITIATING', 'Vitiating factors', '', [
                ('EN-CONTRACT-LEER-VITIATING-MISTAKE', 'Mistake', '', [
                    ('EN-Z-BELL-LEVER', 'Bell v Lever Brothers Ltd', 'zaak:[1932] AC 161', []),
                    ('EN-Z-GREAT-PEACE', 'Great Peace Shipping Ltd v Tsavliris Salvage (International) Ltd', 'zaak:[2002] EWCA Civ 1407', []),
                ]),
                ('EN-CONTRACT-LEER-VITIATING-MISREPRESENTATION-RESCISSION', 'Misrepresentation and rescission', '', [
                    ('EN-Z-DERRY-PEEK', 'Derry v Peek', 'zaak:(1889) 14 App Cas 337', []),
                    ('EN-Z-LEAF-INTERNATIONAL', 'Leaf v International Galleries', 'zaak:[1950] 2 KB 86', []),
                    ('EN-Z-CAR-UNIVERSAL', 'Car and Universal Finance Co Ltd v Caldwell', 'zaak:[1965] 1 QB 525', []),
                ]),
                ('EN-CONTRACT-LEER-VITIATING-DURESS-UNDUE', 'Duress and undue influence', '', [
                    ('EN-Z-UNIVERSE-TANKSHIPS', "Universe Tankships Inc of Monrovia v International Transport Workers' Federation", 'zaak:[1982] 2 All ER 67', []),
                    ('EN-Z-ROYAL-BANK', 'Royal Bank of Scotland plc v Etridge (No 2)', 'zaak:[2001] UKHL 44', []),
                ]),
                ('EN-CONTRACT-LEER-VITIATING-ILLEGALITY-RESTRAINT', 'Illegality and restraint of trade', '', [
                    ('EN-Z-PATEL-MIRZA', 'Patel v Mirza', 'zaak:[2016] UKSC 42', []),
                    ('EN-Z-TILLMAN-EGON', 'Tillman v Egon Zehnder Ltd', 'zaak:[2019] UKSC 32', []),
                ]),
            ]),
            ('EN-CONTRACT-LEER-PRIVITY', 'Privity and assignment', '', [
                ('EN-CONTRACT-LEER-PRIVITY-THIRD-PARTIES', 'Third parties', '', [
                    ('EN-Z-TWEDDLE-ATKINSON', 'Tweddle v Atkinson', 'zaak:(1861) 1 B & S 393', []),
                ]),
                ('EN-CONTRACT-LEER-PRIVITY-ASSIGNMENT', 'Assignment', '', [
                    ('EN-Z-LINDEN-GARDENS', 'Linden Gardens Trust Ltd v Lenesta Sludge Disposals Ltd', 'zaak:[1994] 1 AC 85', []),
                ]),
            ]),
            ('EN-CONTRACT-LEER-DISCHARGE', 'Discharge', '', [
                ('EN-CONTRACT-LEER-DISCHARGE-BREACH-TERMINATION', 'Breach and termination', '', [
                    ('EN-Z-HONG-KONG', 'Hong Kong Fir Shipping Co Ltd v Kawasaki Kisen Kaisha Ltd', 'zaak:[1962] 2 QB 26', []),
                    ('EN-Z-BUNGE-CORPORATION', 'Bunge Corporation v Tradax Export SA', 'zaak:[1981] 1 WLR 711', []),
                ]),
                ('EN-CONTRACT-LEER-DISCHARGE-FRUSTRATION', 'Frustration', '', [
                    ('EN-Z-TAYLOR-CALDWELL', 'Taylor v Caldwell', 'zaak:(1863) 3 B & S 826', []),
                    ('EN-Z-KRELL-HENRY', 'Krell v Henry', 'zaak:[1903] 2 KB 740', []),
                    ('EN-Z-DAVIS-CONTRACTORS', 'Davis Contractors Ltd v Fareham Urban District Council', 'zaak:[1956] AC 696', []),
                ]),
            ]),
            ('EN-CONTRACT-LEER-REMEDIES', 'Remedies', '', [
                ('EN-CONTRACT-LEER-REMEDIES-DAMAGES', 'Damages', '', [
                    ('EN-Z-HADLEY-BAXENDALE', 'Hadley v Baxendale', 'zaak:(1854) 9 Exch 341', []),
                    ('EN-Z-JARVIS-SWANS', 'Jarvis v Swans Tours Ltd', 'zaak:[1973] QB 233', []),
                ]),
                ('EN-CONTRACT-LEER-REMEDIES-PENALTIES', 'Penalties', '', [
                    ('EN-Z-CAVENDISH-SQUARE', 'Cavendish Square Holding BV v Makdessi', 'zaak:[2015] UKSC 67', []),
                ]),
                ('EN-CONTRACT-LEER-REMEDIES-SPECIFIC-PERFORMANCE', 'Specific performance', '', [
                    ('EN-Z-COOPERATIVE-INSURANCE', 'Co-operative Insurance Society Ltd v Argyll Stores (Holdings) Ltd', 'zaak:[1998] AC 1', []),
                ]),
                ('EN-CONTRACT-LEER-REMEDIES-SETOFF', 'Set-off', '', [
                    ('EN-Z-HANAK-GREEN', 'Hanak v Green', 'zaak:[1958] 2 QB 9', []),
                ]),
            ]),
            ('EN-CONTRACT-LEER-AGENCY', 'Agency and employment', '', [
                ('EN-CONTRACT-LEER-AGENCY-AUTHORITY', 'Authority', '', [
                    ('EN-Z-FREEMAN-LOCKYER', 'Freeman & Lockyer v Buckhurst Park Properties (Mangal) Ltd', 'zaak:[1964] 2 QB 480', []),
                ]),
                ('EN-CONTRACT-LEER-AGENCY-EMPLOYMENT-STATUS', 'Employment status', '', [
                    ('EN-Z-AUTOCLENZ-BELCHER', 'Autoclenz Ltd v Belcher', 'zaak:[2011] UKSC 41', []),
                ]),
            ]),
            ('EN-CONTRACT-LEER-BANKING', 'Banking', '', [
                ('EN-CONTRACT-LEER-BANKING-BANK-ACCOUNTS', 'Bank accounts', '', [
                    ('EN-Z-FOLEY-HILL', 'Foley v Hill', 'zaak:(1848) 2 HLC 28', []),
                ]),
            ]),
        ]),
        ('EN-SGA1979', 'Sale of Goods Act 1979', 'ss 1–64', [
            ('EN-SGA1979-I', 'Part I · Contracts to Which Act Applies', 's 1', []),
            ('EN-SGA1979-II', 'Part II · Formation of the Contract', 'ss 2–15B', []),
            ('EN-SGA1979-III', 'Part III · Effects of the Contract', 'ss 16–26', []),
            ('EN-SGA1979-IV', 'Part IV · Performance of the Contract', 'ss 27–37', []),
            ('EN-SGA1979-V', 'Part V · Rights of Unpaid Seller Against the Goods', 'ss 38–48', []),
            ('EN-SGA1979-5A', 'Part 5A · Additional Rights of Buyer in Consumer Cases', 'ss 48A–48F', []),
            ('EN-SGA1979-VI', 'Part VI · Actions for Breach of the Contract', 'ss 49–54', []),
            ('EN-SGA1979-VII', 'Part VII · Supplementary', 'ss 55–64', []),
        ], 'SGA 1979'),
        ('EN-SGSA1982', 'Supply of Goods and Services Act 1982', 'ss 1–20', [
            ('EN-SGSA1982-I', 'Part I · Supply of Goods', 'ss 1–11', []),
            ('EN-SGSA1982-IA', 'Part IA · Supply of Goods as Respects Scotland', 'ss 11A–11L', []),
            ('EN-SGSA1982-1B', 'Part 1B · Additional Rights of Transferee in Consumer Cases', 'ss 11M–11S', []),
            ('EN-SGSA1982-II', 'Part II · Supply of Services', 'ss 12–16', []),
            ('EN-SGSA1982-III', 'Part III · Supplementary', 'ss 17–20', []),
        ], 'SGSA 1982'),
        ('EN-CRA2015', 'Consumer Rights Act 2015', 'ss 1–101', [
            ('EN-CRA2015-1', 'Part 1 · Consumer contracts for goods, digital content and services', 'ss 1–60', [
                ('EN-CRA2015-1-1', 'Chapter 1 · Introduction', 'ss 1–2', []),
                ('EN-CRA2015-1-2', 'Chapter 2 · Goods', 'ss 3–32', []),
                ('EN-CRA2015-1-3', 'Chapter 3 · Digital content', 'ss 33–47', []),
                ('EN-CRA2015-1-4', 'Chapter 4 · Services', 'ss 48–57', []),
                ('EN-CRA2015-1-5', 'Chapter 5 · General and supplementary provisions', 'ss 58–60', []),
            ]),
            ('EN-CRA2015-2', 'Part 2 · Unfair terms', 'ss 61–76', []),
            ('EN-CRA2015-3', 'Part 3 · Miscellaneous and General', 'ss 77–101', [
                ('EN-CRA2015-3-1', 'Chapter 1 · Enforcement etc', 'ss 77–80', []),
                ('EN-CRA2015-3-2', 'Chapter 2 · Competition', 'ss 81–82', []),
                ('EN-CRA2015-3-3', 'Chapter 3 · Duty of letting agents to publicise fees etc', 'ss 83–88', []),
                ('EN-CRA2015-3-4', 'Chapter 4 · Student complaints scheme', 's 89', []),
                ('EN-CRA2015-3-5', 'Chapter 5 · Secondary ticketing', 'ss 90–95', []),
                ('EN-CRA2015-3-6', 'Chapter 6 · General', 'ss 96–101', []),
            ]),
        ], 'CRA 2015'),
        ('EN-MA1967', 'Misrepresentation Act 1967', 'ss 1–6', [], 'MA 1967'),
        ('EN-UCTA1977', 'Unfair Contract Terms Act 1977', 'ss 1–32', [
            ('EN-UCTA1977-I', 'Part I · Amendment of Law for England and Wales and Northern Ireland', 'ss 1–14', []),
            ('EN-UCTA1977-II', 'Part II · Amendment of Law for Scotland', 'ss 15–25', []),
            ('EN-UCTA1977-III', 'Part III · Provisions Applying to Whole of United Kingdom', 'ss 26–32', []),
        ], 'UCTA 1977'),
        ('EN-CRTPA1999', 'Contracts (Rights of Third Parties) Act 1999', 'ss 1–10', [], 'C(RTP)A 1999'),
        ('EN-LRFCA1943', 'Law Reform (Frustrated Contracts) Act 1943', 'ss 1–3', [], 'LR(FC)A 1943'),
        ('EN-LPIA1998', 'Late Payment of Commercial Debts (Interest) Act 1998', 'ss 1–17', [
            ('EN-LPIA1998-I', 'Part I · Statutory Interest on Qualifying Debts', 'ss 1–6', []),
            ('EN-LPIA1998-II', 'Part II · Contract terms relating to late payment of qualifying debts', 'ss 7–10', []),
            ('EN-LPIA1998-III', 'Part III · General and Supplementary', 'ss 11–17', []),
        ], 'LP(I)A 1998'),
        ('EN-FA1889', 'Factors Act 1889', 'ss 1–17', [], 'FA 1889'),
        ('EN-BEA1882', 'Bills of Exchange Act 1882', 'ss 1–100', [
            ('EN-BEA1882-I', 'Part I · Preliminary', 'ss 1–2', []),
            ('EN-BEA1882-II', 'Part II · Bills of Exchange', 'ss 3–72', []),
            ('EN-BEA1882-III', 'Part III · Cheques on a Banker', 'ss 73–82', []),
            ('EN-BEA1882-IV', 'Part IV · Promissory Notes', 'ss 83–89', []),
            ('EN-BEA1882-4A', 'Part 4A · Presentment of cheques and other instruments by electronic means', 'ss 89A–89F', []),
            ('EN-BEA1882-V', 'Part V · Supplementary', 'ss 90–100', []),
        ], 'BEA 1882'),
    ]),
    ('EN-TORT', 'Tort', '', [
        ('EN-TORT-LEER', 'Leerstukken (rechtspraak)', '', [
            ('EN-TORT-LEER-NEGLIGENCE', 'Negligence', '', [
                ('EN-TORT-LEER-NEGLIGENCE-DUTY-CARE', 'Duty of care', '', [
                    ('EN-Z-DONOGHUE-STEVENSON', 'Donoghue v Stevenson', 'zaak:[1932] AC 562', []),
                    ('EN-Z-CAPARO-INDUSTRIES', 'Caparo Industries plc v Dickman', 'zaak:[1990] 2 AC 605', []),
                    ('EN-Z-ROBINSON-CHIEF', 'Robinson v Chief Constable of West Yorkshire Police', 'zaak:[2018] UKSC 4', []),
                    ('EN-Z-HEDLEY-BYRNE', 'Hedley Byrne & Co Ltd v Heller & Partners Ltd', 'zaak:[1964] AC 465', []),
                    ('EN-Z-WOODLAND-ESSEX', 'Woodland v Essex County Council', 'zaak:[2013] UKSC 66', []),
                ]),
                ('EN-TORT-LEER-NEGLIGENCE-PSYCHIATRIC-INJURY', 'Psychiatric injury', '', [
                    ('EN-Z-ALCOCK-CHIEF', 'Alcock v Chief Constable of South Yorkshire Police', 'zaak:[1992] 1 AC 310', []),
                ]),
                ('EN-TORT-LEER-NEGLIGENCE-CAUSATION-SCOPE', 'Causation and scope of duty', '', [
                    ('EN-Z-FAIRCHILD-GLENHAVEN', 'Fairchild v Glenhaven Funeral Services Ltd', 'zaak:[2002] UKHL 22', []),
                    ('EN-Z-SOUTH-AUSTRALIA', 'South Australia Asset Management Corporation v York Montague Ltd', 'zaak:[1997] AC 191', []),
                ]),
            ]),
            ('EN-TORT-LEER-STRICT', 'Strict and vicarious liability', '', [
                ('EN-TORT-LEER-STRICT-RYLANDS-FLETCHER', 'Rylands v Fletcher', '', [
                    ('EN-Z-RYLANDS-FLETCHER', 'Rylands v Fletcher', 'zaak:(1868) LR 3 HL 330', []),
                ]),
                ('EN-TORT-LEER-STRICT-VICARIOUS-LIABILITY', 'Vicarious liability', '', [
                    ('EN-Z-LISTER-HESLEY', 'Lister v Hesley Hall Ltd', 'zaak:[2001] UKHL 22', []),
                    ('EN-Z-BARCLAYS-BANK', 'Barclays Bank plc v Various Claimants', 'zaak:[2020] UKSC 13', []),
                ]),
            ]),
            ('EN-TORT-LEER-INTENTIONAL', 'Intentional torts', '', [
                ('EN-TORT-LEER-INTENTIONAL-INDUCING-BREACH', 'Inducing breach of contract', '', [
                    ('EN-Z-LUMLEY-GYE', 'Lumley v Gye', 'zaak:(1853) 2 E & B 216', []),
                ]),
                ('EN-TORT-LEER-INTENTIONAL-MALICE', 'Malice', '', [
                    ('EN-Z-BRADFORD-CORPORATION', 'Bradford Corporation v Pickles', 'zaak:[1895] AC 587', []),
                ]),
                ('EN-TORT-LEER-INTENTIONAL-DECEIT', 'Deceit', '', [
                    ('EN-Z-DERRY-PEEK-2', 'Derry v Peek', 'zaak:(1889) 14 App Cas 337', []),
                ]),
            ]),
            ('EN-TORT-LEER-UNJUST', 'Unjust enrichment', '', [
                ('EN-TORT-LEER-UNJUST-FOUNDATIONS', 'Foundations', '', [
                    ('EN-Z-MOSES-MACFERLAN', 'Moses v Macferlan', 'zaak:(1760) 2 Bur 1005', []),
                    ('EN-Z-LIPKIN-GORMAN', 'Lipkin Gorman v Karpnale Ltd', 'zaak:[1991] 2 AC 548', []),
                ]),
                ('EN-TORT-LEER-UNJUST-MISTAKE', 'Mistake', '', [
                    ('EN-Z-KLEINWORT-BENSON', 'Kleinwort Benson Ltd v Lincoln City Council', 'zaak:[1999] 2 AC 349', []),
                ]),
                ('EN-TORT-LEER-UNJUST-MEASURE-ENRICHMENT', 'Measure of enrichment', '', [
                    ('EN-Z-BENEDETTI-SAWIRIS', 'Benedetti v Sawiris', 'zaak:[2013] UKSC 50', []),
                    ('EN-Z-SEMPRA-METALS', 'Sempra Metals Ltd v Inland Revenue Commissioners', 'zaak:[2007] UKHL 34', []),
                ]),
                ('EN-TORT-LEER-UNJUST-SUBROGATION', 'Subrogation', '', [
                    ('EN-Z-BANQUE-FINANCIRE', 'Banque Financière de la Cité v Parc (Battersea) Ltd', 'zaak:[1999] 1 AC 221', []),
                ]),
                ('EN-TORT-LEER-UNJUST-UNREQUESTED-BENEFITS', 'Unrequested benefits', '', [
                    ('EN-Z-FALCKE-SCOTTISH', 'Falcke v Scottish Imperial Insurance Co', 'zaak:(1886) 34 Ch D 234', []),
                ]),
            ]),
        ]),
        ('EN-CPA1987', 'Consumer Protection Act 1987', 'ss 1–50', [
            ('EN-CPA1987-I', 'Part I · Product Liability', 'ss 1–9', []),
            ('EN-CPA1987-II', 'Part II · Consumer Safety', 'ss 10–19', []),
            ('EN-CPA1987-III', 'Part III · Misleading Price Indications', 'ss 20–26', []),
            ('EN-CPA1987-IV', 'Part IV · Enforcement of Parts II and III', 'ss 27–35', []),
            ('EN-CPA1987-V', 'Part V · Miscellaneous and Supplemental', 'ss 36–50', []),
        ], 'CPA 1987'),
        ('EN-OLA1957', 'Occupiers’ Liability Act 1957', 'ss 1–8', [], 'OLA 1957'),
        ('EN-AA1971', 'Animals Act 1971', 'ss 1–13', [], 'AA 1971'),
        ('EN-LRCNA1945', 'Law Reform (Contributory Negligence) Act 1945', 'ss 1–7', [], 'LR(CN)A 1945'),
        ('EN-CLCA1978', 'Civil Liability (Contribution) Act 1978', 'ss 1–10', [], 'CL(C)A 1978'),
        ('EN-FAA1976', 'Fatal Accidents Act 1976', 'ss 1–7', [], 'FAA 1976'),
        ('EN-TIGA1977', 'Torts (Interference with Goods) Act 1977', 'ss 1–17', [], 'T(IG)A 1977'),
    ]),
    ('EN-PROPERTY', 'Property en land law', '', [
        ('EN-PROPERTY-LEER', 'Leerstukken (rechtspraak)', '', [
            ('EN-PROPERTY-LEER-PERSONAL', 'Personal property', '', [
                ('EN-PROPERTY-LEER-PERSONAL-POSSESSION-FINDERS', 'Possession and finders', '', [
                    ('EN-Z-ARMORY-DELAMIRIE', 'Armory v Delamirie', 'zaak:(1722) 1 Str 505', []),
                    ('EN-Z-PARKER-BRITISH', 'Parker v British Airways Board', 'zaak:[1982] QB 1004', []),
                ]),
                ('EN-PROPERTY-LEER-PERSONAL-BAILMENT', 'Bailment', '', [
                    ('EN-Z-COGGS-BERNARD', 'Coggs v Bernard', 'zaak:(1703) 2 Ld Raym 909', []),
                ]),
                ('EN-PROPERTY-LEER-PERSONAL-GIFTS', 'Gifts', '', [
                    ('EN-Z-ROSE', 'Re Rose', 'zaak:[1952] Ch 499', []),
                ]),
                ('EN-PROPERTY-LEER-PERSONAL-RETENTION-TITLE', 'Retention of title and mixing', '', [
                    ('EN-Z-ALUMINIUM-INDUSTRIE', 'Aluminium Industrie Vaassen BV v Romalpa Aluminium Ltd', 'zaak:[1976] 1 WLR 676', []),
                    ('EN-Z-BORDEN-UK', 'Borden (UK) Ltd v Scottish Timber Products Ltd', 'zaak:[1981] Ch 25', []),
                ]),
                ('EN-PROPERTY-LEER-PERSONAL-CHARGES', 'Charges', '', [
                    ('EN-Z-SPECTRUM-PLUS', 'Re Spectrum Plus Ltd', 'zaak:[2005] UKHL 41', []),
                ]),
            ]),
            ('EN-PROPERTY-LEER-LAND', 'Land', '', [
                ('EN-PROPERTY-LEER-LAND-ADVERSE-POSSESSION', 'Adverse possession', '', [
                    ('EN-Z-J-A', 'J A Pye (Oxford) Ltd v Graham', 'zaak:[2002] UKHL 30', []),
                ]),
                ('EN-PROPERTY-LEER-LAND-LEASES', 'Leases', '', [
                    ('EN-Z-STREET-MOUNTFORD', 'Street v Mountford', 'zaak:[1985] AC 809', []),
                ]),
                ('EN-PROPERTY-LEER-LAND-EASEMENTS', 'Easements', '', [
                    ('EN-Z-ELLENBOROUGH-PARK', 'Re Ellenborough Park', 'zaak:[1956] Ch 131', []),
                ]),
                ('EN-PROPERTY-LEER-LAND-COOWNERSHIP', 'Co-ownership', '', [
                    ('EN-Z-STACK-DOWDEN', 'Stack v Dowden', 'zaak:[2007] UKHL 17', []),
                ]),
            ]),
            ('EN-PROPERTY-LEER-TRUSTS', 'Trusts and fiduciaries', '', [
                ('EN-PROPERTY-LEER-TRUSTS-FIDUCIARY-DUTIES', 'Fiduciary duties', '', [
                    ('EN-Z-BOARDMAN-PHIPPS', 'Boardman v Phipps', 'zaak:[1967] 2 AC 46', []),
                ]),
                ('EN-PROPERTY-LEER-TRUSTS-CHARITABLE-PURPOSES', 'Charitable purposes', '', [
                    ('EN-Z-INCOME-TAX', 'Income Tax Special Purposes Commissioners v Pemsel', 'zaak:[1891] AC 531', []),
                ]),
                ('EN-PROPERTY-LEER-TRUSTS-UNINCORPORATED-ASSOCIATIONS', 'Unincorporated associations', '', [
                    ('EN-Z-CONSERVATIVE-UNIONIST', 'Conservative and Unionist Central Office v Burrell', 'zaak:[1982] 1 WLR 522', []),
                ]),
            ]),
        ]),
        ('EN-LPA1925', 'Law of Property Act 1925', 'ss 1–209', [
            ('EN-LPA1925-I', 'Part I · General Principles as to Legal Estates, Equitable Interests and Powers', 'ss 1–39', []),
            ('EN-LPA1925-II', 'Part II · Contracts, Conveyances and other Instruments', 'ss 40–84', []),
            ('EN-LPA1925-III', 'Part III · Mortgages, Rentcharges, and Powers of Attorney', 'ss 85–125', []),
            ('EN-LPA1925-IV', 'Part IV · Equitable Interests and things in Action', 'ss 130–138', []),
            ('EN-LPA1925-V', 'Part V · Leases and Tenancies', 'ss 139–154', []),
            ('EN-LPA1925-VI', 'Part VI · Powers', 'ss 155–160', []),
            ('EN-LPA1925-VII', 'Part VII · Perpetuities and Accumulations', 'ss 161–166', []),
            ('EN-LPA1925-VIII', 'Part VIII · Married Women and Lunatics', 's 171', []),
            ('EN-LPA1925-IX', 'Part IX · Voidable Dispositions', 'ss 172–174', []),
            ('EN-LPA1925-X', 'Part X · Wills', 'ss 175–179', []),
            ('EN-LPA1925-XI', 'Part XI · Miscellaneous', 'ss 180–200', []),
            ('EN-LPA1925-XII', 'Part XII · Construction, Jurisdiction, and General Provisions', 'ss 201–209', []),
        ], 'LPA 1925'),
        ('EN-LPMPA1989', 'Law of Property (Miscellaneous Provisions) Act 1989', 'ss 1–6', [], 'LP(MP)A 1989'),
        ('EN-LRA2002', 'Land Registration Act 2002', 'ss 1–136', [
            ('EN-LRA2002-1', 'Part 1 · Preliminary', 'ss 1–2', []),
            ('EN-LRA2002-2', 'Part 2 · First registration of title', 'ss 3–22', [
                ('EN-LRA2002-2-1', 'Chapter 1 · First registration', 'ss 3–14', []),
                ('EN-LRA2002-2-2', 'Chapter 2 · Cautions against first registration', 'ss 15–22', []),
            ]),
            ('EN-LRA2002-3', 'Part 3 · Dispositions of registered land', 'ss 23–31', []),
            ('EN-LRA2002-4', 'Part 4 · Notices and restrictions', 'ss 32–47', []),
            ('EN-LRA2002-5', 'Part 5 · Charges', 'ss 48–57', []),
            ('EN-LRA2002-6', 'Part 6 · Registration: general', 'ss 58–78', []),
            ('EN-LRA2002-7', 'Part 7 · Special cases', 'ss 79–90', []),
            ('EN-LRA2002-8', 'Part 8 · Electronic conveyancing', 'ss 91–95', []),
            ('EN-LRA2002-9', 'Part 9 · Adverse possession', 'ss 96–98', []),
            ('EN-LRA2002-10', 'Part 10 · Land registry', 'ss 99–106', []),
            ('EN-LRA2002-11', 'Part 11 · Adjudication', 'ss 107–114', []),
            ('EN-LRA2002-12', 'Part 12 · Miscellaneous and general', 'ss 115–136', []),
        ], 'LRA 2002'),
        ('EN-TOLATA1996', 'Trusts of Land and Appointment of Trustees Act 1996', 'ss 1–27', [
            ('EN-TOLATA1996-I', 'Part I · Trusts of Land', 'ss 1–18', []),
            ('EN-TOLATA1996-II', 'Part II · Appointment and Retirement of Trustees', 'ss 19–21', []),
            ('EN-TOLATA1996-III', 'Part III · Supplementary', 'ss 22–27', []),
        ], 'TOLATA 1996'),
    ]),
    ('EN-REMEDIES', 'Limitation en rechtsmiddelen', '', [
        ('EN-LA1980', 'Limitation Act 1980', 'ss 1–41', [
            ('EN-LA1980-I', 'Part I · Ordinary Time Limits for Different Classes of Action', 'ss 1–27D', []),
            ('EN-LA1980-II', 'Part II · Extension or Exclusion of Ordinary Time Limits', 'ss 28–33B', []),
            ('EN-LA1980-III', 'Part III · Miscellaneous and General', 'ss 34–41', []),
        ], 'LA 1980'),
        ('EN-SCA1981', 'Senior Courts Act 1981', 'ss 1–153', [
            ('EN-SCA1981-I', 'Part I · CONSTITUTION OF Senior Courts', 'ss 1–14', []),
            ('EN-SCA1981-II', 'Part II · Jurisdiction', 'ss 15–52A', [
                ('EN-SCA1981-II-X', 'The Court of Appeal', 'ss 15–18', []),
                ('EN-SCA1981-II-XX', 'The High Court', 'ss 19–44', []),
                ('EN-SCA1981-II-XXX', 'The Crown Court', 'ss 45–48', []),
                ('EN-SCA1981-II-XXXX', 'General Provisions', 'ss 49–52A', []),
            ]),
            ('EN-SCA1981-III', 'Part III · Practice and Procedure', 'ss 53–87', [
                ('EN-SCA1981-III-X', 'The Court of Appeal', 'ss 53–60', []),
                ('EN-SCA1981-III-XX', 'The High Court', 'ss 61–72', []),
                ('EN-SCA1981-III-XXX', 'The Crown Court', 'ss 73–83', []),
                ('EN-SCA1981-III-XXXX', 'Rules of Court', 'ss 84–87', []),
            ]),
            ('EN-SCA1981-IV', 'Part IV · Officers and Offices', 'ss 88–104', []),
            ('EN-SCA1981-V', 'Part V · Probate Causes and Matters', 'ss 105–128', []),
            ('EN-SCA1981-VI', 'Part VI · Miscellaneous and Supplementary', 'ss 129–153', []),
        ], 'SCA 1981'),
    ]),
    ('EN-PERSONS', 'Persons en family law', '', [
        ('EN-PERSONS-LEER', 'Leerstukken (rechtspraak)', '', [
            ('EN-PERSONS-LEER-MARRIAGE', 'Marriage', '', [
                ('EN-PERSONS-LEER-MARRIAGE-DEFINITION-MARRIAGE', 'Definition of marriage', '', [
                    ('EN-Z-HYDE-HYDE', 'Hyde v Hyde', 'zaak:(1866) LR 1 P & D 130', []),
                ]),
                ('EN-PERSONS-LEER-MARRIAGE-FINANCIAL-PROVISION', 'Financial provision on divorce', '', [
                    ('EN-Z-WHITE-WHITE', 'White v White', 'zaak:[2001] 1 AC 596', []),
                    ('EN-Z-MILLER-MILLER', 'Miller v Miller', 'zaak:[2006] UKHL 24', []),
                ]),
            ]),
        ]),
        ('EN-FLRA1969', 'Family Law Reform Act 1969', 'ss 1–28', [
            ('EN-FLRA1969-I', 'Part I · Reduction of Age of Majority and Related Provisions', 'ss 1–13', []),
            ('EN-FLRA1969-II', 'Part II · Property Rights of Illegitimate Children', 'ss 14–19', []),
            ('EN-FLRA1969-III', 'Part III · Provisions for use of Blood Tests in determining Paternity', 'ss 20–25', []),
            ('EN-FLRA1969-IV', 'Part IV · Miscellaneous and General', 'ss 26–28', []),
        ], 'FLRA 1969'),
        ('EN-MCA2005', 'Mental Capacity Act 2005', 'ss 1–69', [
            ('EN-MCA2005-1', 'Part 1 · Persons who lack capacity', 'ss 1–44', []),
            ('EN-MCA2005-2', 'Part 2 · The Court of Protection and the Public Guardian', 'ss 45–61', []),
            ('EN-MCA2005-3', 'Part 3 · Miscellaneous and general', 'ss 62–69', []),
        ], 'MCA 2005'),
        ('EN-DMPA1973', 'Domicile and Matrimonial Proceedings Act 1973', 'ss 1–17', [
            ('EN-DMPA1973-I', 'Part I · Domicile', 'ss 1–4', []),
            ('EN-DMPA1973-II', 'Part II · Jurisdiction in Matrimonial Proceedings (england and Wales)', 'ss 5–6', []),
            ('EN-DMPA1973-III', 'Part III · Jurisdiction in Consistorial Causes (scotland)', 'ss 7–12', []),
            ('EN-DMPA1973-V', 'Part V · Miscellaneous and General', 'ss 15–17', []),
        ], 'DMPA 1973'),
        ('EN-MCA1973', 'Matrimonial Causes Act 1973', 'ss 1–55', [
            ('EN-MCA1973-I', 'Part I · Divorce, Nullity and Other Matrimonial Suits', 'ss 1–20', []),
            ('EN-MCA1973-II', 'Part II · Financial Relief for Parties to Marriage and Children of Family', 'ss 21–40A', []),
            ('EN-MCA1973-III', 'Part III · Protection, Custody, etc., of Children', 'ss 41–44', []),
            ('EN-MCA1973-IV', 'Part IV · Miscellaneous and Supplemental', 'ss 45–55', []),
        ], 'MCA 1973'),
        ('EN-CPA2004', 'Civil Partnership Act 2004', 'ss 1–264', [
            ('EN-CPA2004-1', 'Part 1 · Introduction', 's 1', []),
            ('EN-CPA2004-2', 'Part 2 · Civil partnership: England and Wales', 'ss 2–84', [
                ('EN-CPA2004-2-1', 'Chapter 1 · Registration', 'ss 2–36', []),
                ('EN-CPA2004-2-2', 'Chapter 2 · Dissolution, nullity and other proceedings', 'ss 37–64', []),
                ('EN-CPA2004-2-3', 'Chapter 3 · Property and financial arrangements', 'ss 65–72', []),
                ('EN-CPA2004-2-4', 'Chapter 4 · Civil partnership agreements', 'ss 73–74', []),
                ('EN-CPA2004-2-5', 'Chapter 5 · Children', 'ss 75–79', []),
                ('EN-CPA2004-2-6', 'Chapter 6 · Miscellaneous', 'ss 80–84', []),
            ]),
            ('EN-CPA2004-3', 'Part 3 · Civil partnership: Scotland', 'ss 85–136', [
                ('EN-CPA2004-3-1', 'Chapter 1 · Formation and eligibility', 'ss 85–86', []),
                ('EN-CPA2004-3-2', 'Chapter 2 · Registration', 'ss 87–100', []),
                ('EN-CPA2004-3-3', 'Chapter 3 · Occupancy rights and tenancies', 'ss 101–112', []),
                ('EN-CPA2004-3-4', 'Chapter 4 · Interdicts', 'ss 113–116', []),
                ('EN-CPA2004-3-5', 'Chapter 5 · Dissolution, separation and nullity', 'ss 117–125', []),
                ('EN-CPA2004-3-6', 'Chapter 6 · Miscellaneous and interpretation', 'ss 126–136', []),
            ]),
            ('EN-CPA2004-4', 'Part 4 · Civil partnership: Northern Ireland', 'ss 137–209', [
                ('EN-CPA2004-4-1', 'Chapter 1 · Registration', 'ss 137–160', []),
                ('EN-CPA2004-4-2', 'Chapter 2 · Dissolution, nullity and other proceedings', 'ss 161–190', []),
                ('EN-CPA2004-4-3', 'Chapter 3 · Property and financial arrangements', 'ss 191–196', []),
                ('EN-CPA2004-4-4', 'Chapter 4 · Civil partnership agreements', 'ss 197–198', []),
                ('EN-CPA2004-4-5', 'Chapter 5 · Children', 'ss 199–203', []),
                ('EN-CPA2004-4-6', 'Chapter 6 · Miscellaneous', 'ss 204–209', []),
            ]),
            ('EN-CPA2004-5', 'Part 5 · Civil partnership formed or dissolved abroad etc', 'ss 210–245', [
                ('EN-CPA2004-5-1', 'Chapter 1 · Registration outside UK under Order in Council', 'ss 210–211', []),
                ('EN-CPA2004-5-2', 'Chapter 2 · Overseas relationships treated as civil partnerships', 'ss 212–218', []),
                ('EN-CPA2004-5-3', 'Chapter 3 · Dissolution etc.: jurisdiction and recognition', 'ss 219–238', []),
                ('EN-CPA2004-5-4', 'Chapter 4 · Miscellaneous and supplementary', 'ss 239–245', []),
            ]),
            ('EN-CPA2004-6', 'Part 6 · Relationships arising through civil partnership', 'ss 246–248', []),
            ('EN-CPA2004-7', 'Part 7 · Miscellaneous', 'ss 249–257', []),
            ('EN-CPA2004-8', 'Part 8 · Supplementary', 'ss 258–264', []),
        ], 'CPA 2004'),
        ('EN-HFEA2008', 'Human Fertilisation and Embryology Act 2008', 'ss 1–69', [
            ('EN-HFEA2008-1', 'Part 1 · Amendments of the Human Fertilisation and Embryology Act 1990', 'ss 1–32', []),
            ('EN-HFEA2008-2', 'Part 2 · Parenthood in cases involving assisted reproduction', 'ss 33–58', []),
            ('EN-HFEA2008-3', 'Part 3 · Miscellaneous and General', 'ss 59–69', []),
        ], 'HFEA 2008'),
        ('EN-CA1989', 'Children Act 1989', 'ss 1–108', [
            ('EN-CA1989-I', 'Part I · Introductory', 'ss 1–7', []),
            ('EN-CA1989-II', 'Part II · Orders With Respect To Children In Family Proceedings', 'ss 8–16A', []),
            ('EN-CA1989-III', 'Part III · Support for Children and Families Provided by Local Authorities in England', 'ss 16B–30A', []),
            ('EN-CA1989-IV', 'Part IV · Care and Supervision', 'ss 31–42', []),
            ('EN-CA1989-V', 'Part V · Protection of Children', 'ss 43–52', []),
            ('EN-CA1989-VI', 'Part VI · Community Homes', 'ss 53–58', []),
            ('EN-CA1989-VII', 'Part VII · Voluntary Homes and Voluntary Organisations', 'ss 59–62', []),
            ('EN-CA1989-VIII', 'Part VIII · Registered Children’s Homes', 'ss 63–65A', []),
            ('EN-CA1989-IX', 'Part IX · Private Arrangements for Fostering Children', 'ss 66–70', []),
            ('EN-CA1989-X', 'Part X · Child Minding and Day Care for Young Children', 'ss 71–79', []),
            ('EN-CA1989-XA', 'Part XA · Child Minding and Day Care for Children in . . . Wales', 'ss 79A–79X', []),
            ('EN-CA1989-XI', 'Part XI · Secretary of State’s Supervisory Functions and Responsibilities', 'ss 80–84', []),
            ('EN-CA1989-XII', 'Part XII · Miscellaneous and General', 'ss 85–108', []),
        ], 'CA 1989'),
        ('EN-ACA2002', 'Adoption and Children Act 2002', 'ss 1–150', [
            ('EN-ACA2002-1', 'Part 1 · Adoption', 'ss 1–110', [
                ('EN-ACA2002-1-1', 'Chapter 1 · Introductory', 's 1', []),
                ('EN-ACA2002-1-2', 'Chapter 2 · The Adoption Service', 'ss 2–17', []),
                ('EN-ACA2002-1-3', 'Chapter 3 · Placement for adoption and adoption orders', 'ss 18–65', []),
                ('EN-ACA2002-1-4', 'Chapter 4 · Status of Adopted Children', 'ss 66–76', []),
                ('EN-ACA2002-1-5', 'Chapter 5 · The Registers', 'ss 77–82', []),
                ('EN-ACA2002-1-6', 'Chapter 6 · Adoptions with a foreign element', 'ss 83–91A', []),
                ('EN-ACA2002-1-7', 'Chapter 7 · Miscellaneous', 'ss 92–110', []),
            ]),
            ('EN-ACA2002-2', 'Part 2 · Amendments of the Children Act 1989', 'ss 111–122', []),
            ('EN-ACA2002-3', 'Part 3 · Miscellaneous and final provisions', 'ss 123–150', [
                ('EN-ACA2002-3-1', 'Chapter 1 · Miscellaneous', 'ss 123–139', []),
                ('EN-ACA2002-3-2', 'Chapter 2 · Final provisions', 'ss 140–150', []),
            ]),
        ], 'ACA 2002'),
    ]),
    ('EN-SUCCESSION', 'Succession', '', [
        ('EN-SUCCESSION-LEER', 'Leerstukken (rechtspraak)', '', [
            ('EN-SUCCESSION-LEER-FAMILY', 'Family provision', '', [
                ('EN-SUCCESSION-LEER-FAMILY-ADULT-CHILDREN', 'Adult children', '', [
                    ('EN-Z-ILOTT-BLUE', 'Ilott v The Blue Cross', 'zaak:[2017] UKSC 17', []),
                ]),
            ]),
        ]),
        ('EN-WA1837', 'Wills Act 1837', 'ss 2–36', [], 'WA 1837'),
        ('EN-AEA1925', 'Administration of Estates Act 1925', 'ss 1–58', [
            ('EN-AEA1925-I', 'Part I · Devolution of Real Estate', 'ss 1–3', []),
            ('EN-AEA1925-II', 'Part II · Executors and Administrators', 'ss 4–31', []),
            ('EN-AEA1925-III', 'Part III · Administration of Assets', 'ss 32–44', []),
            ('EN-AEA1925-IV', 'Part IV · Distribution of Residuary Estate', 'ss 45–52', []),
            ('EN-AEA1925-V', 'Part V · Supplemental', 'ss 53–58', []),
        ], 'AEA 1925'),
        ('EN-IPFDA1975', 'Inheritance (Provision for Family and Dependants) Act 1975', 'ss 1–27', [], 'I(PFD)A 1975'),
    ]),
    ('EN-COMPANIES', 'Companies, partnership en insolvency', '', [
        ('EN-CA2006', 'Companies Act 2006', 'ss 1–1300', [
            ('EN-CA2006-1', 'Part 1 · General introductory provisions', 'ss 1–6', []),
            ('EN-CA2006-2', 'Part 2 · Company formation', 'ss 7–16', []),
            ('EN-CA2006-3', "Part 3 · A company's constitution", 'ss 17–38', [
                ('EN-CA2006-3-1', 'Chapter 1 · Introductory', 's 17', []),
                ('EN-CA2006-3-2', 'Chapter 2 · Articles of association', 'ss 18–28', []),
                ('EN-CA2006-3-3', "Chapter 3 · Resolutions and agreements affecting a company's constitution", 'ss 29–30', []),
                ('EN-CA2006-3-4', 'Chapter 4 · Miscellaneous and supplementary provisions', 'ss 31–38', []),
            ]),
            ('EN-CA2006-4', "Part 4 · A company's capacity and related matters", 'ss 39–52', []),
            ('EN-CA2006-5', "Part 5 · A company's name", 'ss 53–85', [
                ('EN-CA2006-5-1', 'Chapter 1 · General requirements', 'ss 53–57C', []),
                ('EN-CA2006-5-2', 'Chapter 2 · Indications of company type or legal form', 'ss 58–65', []),
                ('EN-CA2006-5-3', 'Chapter 3 · Similarity to other names', 'ss 66–74', []),
                ('EN-CA2006-5-4', 'Chapter 4 · Other powers of the Secretary of State and the registrar', 'ss 75–76D', []),
                ('EN-CA2006-5-4A', 'Chapter 4A · Exceptions', 's 76E', []),
                ('EN-CA2006-5-5', 'Chapter 5 · Change of name', 'ss 77–81', []),
                ('EN-CA2006-5-6', 'Chapter 6 · Trading disclosures', 'ss 82–85', []),
            ]),
            ('EN-CA2006-6', "Part 6 · A company's registered office and email address", 'ss 86–88B', []),
            ('EN-CA2006-7', "Part 7 · Re-registration as a means of altering a company's status", 'ss 89–111', []),
            ('EN-CA2006-8', "Part 8 · A company's members", 'ss 112–144', [
                ('EN-CA2006-8-1', 'Chapter 1 · The members of a company', 's 112', []),
                ('EN-CA2006-8-2', 'Chapter 2 · Register of members', 'ss 112A–128ZA', []),
                ('EN-CA2006-8-2A', 'Chapter 2A · Option to keep information on central register', 'ss 128A–128K', []),
                ('EN-CA2006-8-3', 'Chapter 3 · Overseas branch registers', 'ss 129–135', []),
                ('EN-CA2006-8-4', 'Chapter 4 · Prohibition on subsidiary being member of its holding company', 'ss 136–144', []),
            ]),
            ('EN-CA2006-9', "Part 9 · Exercise of members' rights", 'ss 145–153', []),
            ('EN-CA2006-10', "Part 10 · A company's directors", 'ss 154–259', [
                ('EN-CA2006-10-1', 'Chapter 1 · Appointment and removal of directors', 'ss 154–169A', []),
                ('EN-CA2006-10-2', 'Chapter 2 · General duties of directors', 'ss 170–181', []),
                ('EN-CA2006-10-3', 'Chapter 3 · Declaration of interest in existing transaction or arrangement', 'ss 182–187', []),
                ('EN-CA2006-10-4', 'Chapter 4 · Transactions with directors requiring approval of members', 'ss 188–226', []),
                ('EN-CA2006-10-4A', 'Chapter 4A · Directors of quoted companies and traded companies: special provision', 'ss 226A–226F', []),
                ('EN-CA2006-10-5', "Chapter 5 · Directors' service contracts", 'ss 227–230', []),
                ('EN-CA2006-10-6', 'Chapter 6 · Contracts with sole members who are directors', 's 231', []),
                ('EN-CA2006-10-7', "Chapter 7 · Directors' liabilities", 'ss 232–239', []),
                ('EN-CA2006-10-8', "Chapter 8 · Directors' residential addresses: protection from disclosure", 'ss 240–246', []),
                ('EN-CA2006-10-9', 'Chapter 9 · Supplementary provisions', 'ss 247–259', []),
            ]),
            ('EN-CA2006-11', 'Part 11 · Derivative claims and proceedings by members', 'ss 260–269', [
                ('EN-CA2006-11-1', 'Chapter 1 · Derivative claims in England and Wales or Northern Ireland', 'ss 260–264', []),
                ('EN-CA2006-11-2', 'Chapter 2 · Derivative proceedings in Scotland', 'ss 265–269', []),
            ]),
            ('EN-CA2006-12', 'Part 12 · Company secretaries', 'ss 270–280', []),
            ('EN-CA2006-13', 'Part 13 · Resolutions and meetings', 'ss 281–361', [
                ('EN-CA2006-13-1', 'Chapter 1 · General provisions about resolutions', 'ss 281–287', []),
                ('EN-CA2006-13-2', 'Chapter 2 · Written resolutions', 'ss 288–300', []),
                ('EN-CA2006-13-3', 'Chapter 3 · Resolutions at meetings', 'ss 301–335', []),
                ('EN-CA2006-13-4', 'Chapter 4 · Public companies and traded companies: additional requirements for AGMs', 'ss 336–340B', []),
                ('EN-CA2006-13-5', 'Chapter 5 · Additional requirements for quoted companies AND TRADED COMPANIES', 'ss 341–354', []),
                ('EN-CA2006-13-6', 'Chapter 6 · Records of resolutions and meetings', 'ss 355–359', []),
                ('EN-CA2006-13-7', 'Chapter 7 · Supplementary provisions', 'ss 360–361', []),
            ]),
            ('EN-CA2006-14', 'Part 14 · Control of political donations and expenditure', 'ss 362–379', []),
            ('EN-CA2006-15', 'Part 15 · Accounts and reports', 'ss 380–474', [
                ('EN-CA2006-15-1', 'Chapter 1 · Introduction', 'ss 380–385', []),
                ('EN-CA2006-15-2', 'Chapter 2 · Accounting records', 'ss 386–389', []),
                ('EN-CA2006-15-3', "Chapter 3 · A company's financial year", 'ss 390–392', []),
                ('EN-CA2006-15-4', 'Chapter 4 · Annual accounts', 'ss 393–414', []),
                ('EN-CA2006-15-4A', 'Chapter 4A · Strategic Report', 'ss 414A–414D', []),
                ('EN-CA2006-15-5', "Chapter 5 · Directors' report", 'ss 415–419A', []),
                ('EN-CA2006-15-6', "Chapter 6 · Quoted companies and traded companies: directors' remuneration report", 'ss 420–422A', []),
                ('EN-CA2006-15-7', 'Chapter 7 · Publication of accounts and reports', 'ss 423–436', []),
                ('EN-CA2006-15-8', 'Chapter 8 · Public companies: laying of accounts and reports before general meeting', 'ss 437–438', []),
                ('EN-CA2006-15-9', "Chapter 9 · Quoted companies and traded companies: members' approval of directors' remuneration report", 'ss 439–440', []),
                ('EN-CA2006-15-10', 'Chapter 10 · Filing of accounts and reports', 'ss 441–453', []),
                ('EN-CA2006-15-11', 'Chapter 11 · Revision of defective accounts and reports', 'ss 454–462', []),
                ('EN-CA2006-15-12', 'Chapter 12 · Supplementary provisions', 'ss 463–474', []),
            ]),
            ('EN-CA2006-16', 'Part 16 · Audit', 'ss 475–539', [
                ('EN-CA2006-16-1', 'Chapter 1 · Requirement for audited accounts', 'ss 475–484', []),
                ('EN-CA2006-16-2', 'Chapter 2 · Appointment of auditors', 'ss 485–494A', []),
                ('EN-CA2006-16-3', 'Chapter 3 · Functions of auditor', 'ss 495–509', []),
                ('EN-CA2006-16-4', 'Chapter 4 · Removal, resignation, etc of auditors', 'ss 510–526', []),
                ('EN-CA2006-16-5', 'Chapter 5 · Quoted companies: right of members to raise audit concerns at accounts meeting', 'ss 527–531', []),
                ('EN-CA2006-16-6', "Chapter 6 · Auditors' liability", 'ss 532–538A', []),
                ('EN-CA2006-16-7', 'Chapter 7 · Supplementary provisions', 's 539', []),
            ]),
            ('EN-CA2006-17', "Part 17 · A company's share capital", 'ss 540–657', [
                ('EN-CA2006-17-1', 'Chapter 1 · Shares and share capital of a company', 'ss 540–548', []),
                ('EN-CA2006-17-2', 'Chapter 2 · Allotment of shares: general provisions', 'ss 549–559', []),
                ('EN-CA2006-17-3', "Chapter 3 · Allotment of equity securities: existing shareholders' right of pre-emption", 'ss 560–577', []),
                ('EN-CA2006-17-4', 'Chapter 4 · Public companies: allotment where issue not fully subscribed', 'ss 578–579', []),
                ('EN-CA2006-17-5', 'Chapter 5 · Payment for shares', 'ss 580–592', []),
                ('EN-CA2006-17-6', 'Chapter 6 · Public companies: independent valuation of non-cash consideration', 'ss 593–609', []),
                ('EN-CA2006-17-7', 'Chapter 7 · Share premiums', 'ss 610–616', []),
                ('EN-CA2006-17-8', 'Chapter 8 · Alteration of share capital', 'ss 617–628', []),
                ('EN-CA2006-17-9', 'Chapter 9 · Classes of share and class rights', 'ss 629–640', []),
                ('EN-CA2006-17-10', 'Chapter 10 · Reduction of share capital', 'ss 641–653', []),
                ('EN-CA2006-17-11', 'Chapter 11 · Miscellaneous and supplementary provisions', 'ss 654–657', []),
            ]),
            ('EN-CA2006-18', 'Part 18 · Acquisition by limited company of its own shares', 'ss 658–737', [
                ('EN-CA2006-18-1', 'Chapter 1 · General provisions', 'ss 658–676', []),
                ('EN-CA2006-18-2', 'Chapter 2 · Financial assistance for purchase of own shares', 'ss 677–683', []),
                ('EN-CA2006-18-3', 'Chapter 3 · Redeemable shares', 'ss 684–689', []),
                ('EN-CA2006-18-4', 'Chapter 4 · Purchase of own shares', 'ss 690–708', []),
                ('EN-CA2006-18-5', 'Chapter 5 · Redemption or purchase by private company out of capital', 'ss 709–723', []),
                ('EN-CA2006-18-6', 'Chapter 6 · Treasury shares', 'ss 724–732', []),
                ('EN-CA2006-18-7', 'Chapter 7 · Supplementary provisions', 'ss 733–737', []),
            ]),
            ('EN-CA2006-19', 'Part 19 · Debentures', 'ss 738–754', []),
            ('EN-CA2006-20', 'Part 20 · Private and public companies', 'ss 755–767', [
                ('EN-CA2006-20-1', 'Chapter 1 · Prohibition of public offers by private companies', 'ss 755–760', []),
                ('EN-CA2006-20-2', 'Chapter 2 · Minimum share capital requirement for public companies', 'ss 761–767', []),
            ]),
            ('EN-CA2006-21', 'Part 21 · Certification and transfer of securities', 'ss 768–790', [
                ('EN-CA2006-21-1', 'Chapter 1 · Certification and transfer of securities: general', 'ss 768–782', []),
                ('EN-CA2006-21-2', 'Chapter 2 · Evidencing and transfer of title to securities without written instrument', 'ss 783–790', []),
            ]),
            ('EN-CA2006-21A', 'Part 21A · Information about people with significant control', 'ss 790A–790ZH', [
                ('EN-CA2006-21A-1', 'Chapter 1 · Introduction', 'ss 790A–790CA', []),
                ('EN-CA2006-21A-2', 'Chapter 2 · Information-gathering', 'ss 790CB–790L', []),
                ('EN-CA2006-21A-2A', 'Chapter 2A · Duty to notify registrar of persons with significant control and ID verification', 'ss 790LA–790LT', []),
                ('EN-CA2006-21A-3', 'Chapter 3 · Register of people with significant control', 'ss 790M–790VA', []),
                ('EN-CA2006-21A-4', 'Chapter 4 · Alternative method of record-keeping', 'ss 790W–790ZE', []),
                ('EN-CA2006-21A-5', 'Chapter 5 · Protection from disclosure', 'ss 790ZF–790ZH', []),
            ]),
            ('EN-CA2006-22', "Part 22 · Information about interests in a company's shares", 'ss 791–828', []),
            ('EN-CA2006-23', 'Part 23 · Distributions', 'ss 829–853', [
                ('EN-CA2006-23-1', 'Chapter 1 · Restrictions on when distributions may be made', 'ss 829–835', []),
                ('EN-CA2006-23-2', 'Chapter 2 · Justification of distribution by reference to accounts', 'ss 836–840', []),
                ('EN-CA2006-23-3', 'Chapter 3 · Supplementary provisions', 'ss 841–853', []),
            ]),
            ('EN-CA2006-24', 'Part 24 · Annual confirmation of accuracy of information on register', 'ss 853A–859', []),
            ('EN-CA2006-25', 'Part 25 · Company charges', 'ss 859A–894', [
                ('EN-CA2006-25-A1', 'Chapter A1 · Registration of company charges', 'ss 859A–859Q', []),
                ('EN-CA2006-25-1', 'Chapter 1 · Companies registered in England and Wales or in Northern Ireland', 'ss 860–877', []),
                ('EN-CA2006-25-2', 'Chapter 2 · Companies registered in Scotland', 'ss 878–892', []),
                ('EN-CA2006-25-3', 'Chapter 3 · Powers of the Secretary of State', 'ss 893–894', []),
            ]),
            ('EN-CA2006-26', 'Part 26 · Arrangements and reconstructions: general', 'ss 895–901', []),
            ('EN-CA2006-26A', 'Part 26A · Arrangements and reconstructions: companies in financial difficulty', 'ss 901A–901L', []),
            ('EN-CA2006-27', 'Part 27 · Mergers and divisions of public companies', 'ss 902–941', [
                ('EN-CA2006-27-1', 'Chapter 1 · Introductory', 'ss 902–903', []),
                ('EN-CA2006-27-2', 'Chapter 2 · Merger', 'ss 904–918A', []),
                ('EN-CA2006-27-3', 'Chapter 3 · Division', 'ss 919–934', []),
                ('EN-CA2006-27-4', 'Chapter 4 · Supplementary provisions', 'ss 935–941', []),
            ]),
            ('EN-CA2006-28', 'Part 28 · Takeovers etc', 'ss 942–992', [
                ('EN-CA2006-28-1', 'Chapter 1 · The Takeover Panel', 'ss 942–965', []),
                ('EN-CA2006-28-2', 'Chapter 2 · Impediments to takeovers', 'ss 966–973', []),
                ('EN-CA2006-28-3', 'Chapter 3 · “Squeeze-out” and “Sell-out”', 'ss 974–991', []),
                ('EN-CA2006-28-4', 'Chapter 4 · Amendments to Part 7 of the Companies Act 1985', 's 992', []),
            ]),
            ('EN-CA2006-29', 'Part 29 · Fraudulent trading', 's 993', []),
            ('EN-CA2006-30', 'Part 30 · Protection of members against unfair prejudice', 'ss 994–999', []),
            ('EN-CA2006-31', 'Part 31 · Dissolution and restoration to the register', 'ss 1000–1034', [
                ('EN-CA2006-31-1', 'Chapter 1 · Striking off', 'ss 1000–1011', []),
                ('EN-CA2006-31-2', 'Chapter 2 · Property of dissolved company', 'ss 1012–1023', []),
                ('EN-CA2006-31-3', 'Chapter 3 · Restoration to the register', 'ss 1024–1034', []),
            ]),
            ('EN-CA2006-32', 'Part 32 · Company investigations: amendments', 'ss 1035–1039', []),
            ('EN-CA2006-33', 'Part 33 · UK companies not formed under companies legislation', 'ss 1040–1043', [
                ('EN-CA2006-33-1', 'Chapter 1 · Companies not formed under companies legislation but authorised to register', 'ss 1040–1042', []),
                ('EN-CA2006-33-2', 'Chapter 2 · Unregistered companies', 's 1043', []),
            ]),
            ('EN-CA2006-34', 'Part 34 · Overseas companies', 'ss 1044–1059', []),
            ('EN-CA2006-35', 'Part 35 · The registrar of companies', 'ss 1059A–1120', [
                ('EN-CA2006-35-X', 'Scheme of this Part Scheme of this Part (1) The scheme of this Part is as follows', 's 1059A', []),
            ]),
            ('EN-CA2006-36', 'Part 36 · Offences under the Companies Acts and financial penalties', 'ss 1121–1133', []),
            ('EN-CA2006-37', 'Part 37 · Companies: supplementary provisions', 'ss 1134–1157', []),
            ('EN-CA2006-38', 'Part 38 · Companies: interpretation', 'ss 1158–1174', []),
            ('EN-CA2006-39', 'Part 39 · Companies: minor amendments', 'ss 1175–1181', []),
            ('EN-CA2006-40', 'Part 40 · Company directors: foreign disqualification etc', 'ss 1182–1191', []),
            ('EN-CA2006-41', 'Part 41 · Business names', 'ss 1192–1208', [
                ('EN-CA2006-41-1', 'Chapter 1 · Restricted or prohibited names', 'ss 1192–1199A', []),
                ('EN-CA2006-41-2', 'Chapter 2 · Disclosure required in case of individual or partnership', 'ss 1200–1206', []),
                ('EN-CA2006-41-3', 'Chapter 3 · Supplementary', 'ss 1207–1208', []),
            ]),
            ('EN-CA2006-42', 'Part 42 · Statutory Auditors', 'ss 1209–1264', [
                ('EN-CA2006-42-1', 'Chapter 1 · Introductory', 'ss 1209–1211', []),
                ('EN-CA2006-42-2', 'Chapter 2 · Individuals and firms', 'ss 1212–1225G', []),
                ('EN-CA2006-42-3', 'Chapter 3 · Auditors General', 'ss 1226–1238', []),
                ('EN-CA2006-42-4', 'Chapter 4 · The register of auditors etc', 'ss 1239–1240', []),
                ('EN-CA2006-42-4A', 'Chapter 4A · Equivalent Third Countries and Transitional Third Countries', 's 1240A', []),
                ('EN-CA2006-42-4B', 'Chapter 4B · Approved Third Country Competent Authorities', 's 1240B', []),
                ('EN-CA2006-42-5', 'Chapter 5 · Registered third country auditors', 'ss 1241–1247', []),
                ('EN-CA2006-42-6', 'Chapter 6 · Supplementary and general', 'ss 1248–1264', []),
            ]),
            ('EN-CA2006-43', 'Part 43 · Transparency obligations and related matters', 'ss 1265–1273', []),
            ('EN-CA2006-44', 'Part 44 · Miscellaneous provisions', 'ss 1274–1283', []),
            ('EN-CA2006-45', 'Part 45 · Northern Ireland', 'ss 1284–1287', []),
            ('EN-CA2006-46', 'Part 46 · General supplementary provisions', 'ss 1288–1297', []),
            ('EN-CA2006-47', 'Part 47 · Final provisions', 'ss 1298–1300', []),
        ], 'CA 2006'),
        ('EN-PA1890', 'Partnership Act 1890', 'ss 1–50', [], 'PA 1890'),
        ('EN-IA1986', 'Insolvency Act 1986', 'ss 1–444', [
            ('EN-IA1986-I', 'Part I · Company Voluntary Arrangements', 'ss 1–7B', []),
            ('EN-IA1986-II', 'Part II · Administration', 's 8', []),
            ('EN-IA1986-IIX', 'Part II · Administration Orders', 'ss 9–27', []),
            ('EN-IA1986-III', 'Part III · Receivership', 'ss 28–72H', [
                ('EN-IA1986-III-I', 'Chapter I · Receivers and Managers (England and Wales)', 'ss 28–49', []),
                ('EN-IA1986-III-II', 'Chapter II · Receivers (Scotland)', 'ss 50–71', []),
                ('EN-IA1986-III-III', 'Chapter III · Receivers’ Powers in Great Britain as a Whole', 's 72', []),
                ('EN-IA1986-III-IV', 'Chapter IV · Prohibition of Appointment of Administrative Receiver', 'ss 72A–72H', []),
            ]),
            ('EN-IA1986-IV', 'Part IV · Winding Up of Companies Registered under the Companies Acts', 'ss 73–219', [
                ('EN-IA1986-IV-I', 'Chapter I · Preliminary', 'ss 73–83', []),
                ('EN-IA1986-IV-II', 'Chapter II · Voluntary Winding Up (Introductory and General)', 'ss 84–90', []),
                ('EN-IA1986-IV-III', 'Chapter III · Members’ Voluntary Winding Up', 'ss 91–96', []),
                ('EN-IA1986-IV-IV', 'Chapter IV · Creditors’ Voluntary Winding Up', 'ss 97–106', []),
                ('EN-IA1986-IV-V', 'Chapter V · Provisions Applying to both kinds of Voluntary Winding Up', 'ss 107–116', []),
                ('EN-IA1986-IV-VI', 'Chapter VI · Winding Up by the Court', 'ss 117–162', []),
                ('EN-IA1986-IV-VII', 'Chapter VII · Liquidators', 'ss 163–174', []),
                ('EN-IA1986-IV-VIII', 'Chapter VIII · Provisions of General Application in Winding Up', 'ss 174A–200', []),
                ('EN-IA1986-IV-IX', 'Chapter IX · Dissolution of Companies After Winding Up', 'ss 201–205', []),
                ('EN-IA1986-IV-X', 'Chapter X · Malpractice before and during Liquidation; Penalisation of Companies and Company Officers; Investigations and Prosecutions', 'ss 206–219', []),
            ]),
            ('EN-IA1986-V', 'Part V · Winding Up of Unregistered Companies', 'ss 220–229', []),
            ('EN-IA1986-VI', 'Part VI · Miscellaneous Provisions Applying to Companies Which are Insolvent or in Liquidation', 'ss 230–246C', [
                ('EN-IA1986-VI-X', 'Remote attendance at meetings Remote attendance at meetings (1) Subject to subsection (2), this section applies to any', 's 246A', []),
                ('EN-IA1986-VI-XX', 'Giving of notices etc by office-holders Use of websites (1) Subject to subsection (2), where any provision of this', 'ss 246B–246C', []),
            ]),
            ('EN-IA1986-VII', 'Part VII · Interpretation for First Group of Parts', 'ss 247–251', []),
            ('EN-IA1986-7A', 'Part 7A · Debt relief orders', 'ss 251A–251X', []),
            ('EN-IA1986-VIII', 'Part VIII · Individual Voluntary Arrangements', 'ss 252–263G', []),
            ('EN-IA1986-IX', 'Part IX · Bankruptcy', 'ss 263H–371', [
                ('EN-IA1986-IX-A1', 'Chapter A1 · Adjudicators: bankruptcy applications by debtors and bankruptcy orders', 'ss 263H–263O', []),
                ('EN-IA1986-IX-I', 'Chapter I · The court: bankruptcy petitions and bankruptcy orders', 'ss 264–277', []),
                ('EN-IA1986-IX-IA', 'Chapter IA · Commencement and duration of bankruptcy', 'ss 278–282', []),
                ('EN-IA1986-IX-II', 'Chapter II · Protection of Bankrupt’s Estate and Investigation of His Affairs', 'ss 283–291', []),
                ('EN-IA1986-IX-III', 'Chapter III · Trustees in Bankruptcy', 'ss 291A–304', []),
                ('EN-IA1986-IX-IV', 'Chapter IV · Administration by Trustee', 'ss 305–335', []),
                ('EN-IA1986-IX-V', 'Chapter V · Effect of Bankruptcy on Certain Rights Transacttions, Etc', 'ss 335A–349A', []),
                ('EN-IA1986-IX-VI', 'Chapter VI · Bankruptcy Offences', 'ss 350–362', []),
                ('EN-IA1986-IX-VII', 'Chapter VII · Powers of Court In Bankruptcy', 'ss 363–371', []),
            ]),
            ('EN-IA1986-X', 'Part X · Individual Insolvency: General Provisions', 'ss 372–379C', [
                ('EN-IA1986-X-X', '', 's 379A', []),
                ('EN-IA1986-X-XX', '', 'ss 379B–379C', []),
            ]),
            ('EN-IA1986-XI', 'Part XI · Interpretation for Second Group of Parts', 'ss 380–385', []),
            ('EN-IA1986-XII', 'Part XII · Preferential and non-preferential debts in Company and Individual Insolvency', 'ss 386–387A', []),
            ('EN-IA1986-XIII', 'Part XIII · Insolvency Practitioners and their Qualification', 'ss 388–398', []),
            ('EN-IA1986-XIV', 'Part XIV · Public Administration (England and Wales)', 'ss 398A–410', []),
            ('EN-IA1986-XV', 'Part XV · Subordinate Legislation', 'ss 411–422A', []),
            ('EN-IA1986-XVI', 'Part XVI · Provisions Against Debt Avoidance (England and Wales only)', 'ss 423–425', []),
            ('EN-IA1986-XVII', 'Part XVII · Miscellaneous and General', 'ss 426–434', []),
            ('EN-IA1986-17A', 'Part 17A · Supplementary Provisions', 'ss 434A–434E', []),
            ('EN-IA1986-XVIII', 'Part XVIII · Interpretation', 'ss 435–436B', []),
            ('EN-IA1986-XIX', 'Part XIX · Final Provisions', 'ss 437–444', []),
        ], 'IA 1986'),
    ]),
    ('EN-OTHER', 'Overige statutes', '', [
        ('EN-STATUTEOFFRAUDS1677', 'Statute of Frauds 1677', '', [], 'Statute of Frauds 1677'),
    ]),
]
