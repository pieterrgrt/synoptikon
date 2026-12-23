"""Systematiek voor de Verenigde Staten: privaatrecht is statelijk recht.

Wat uniform is, komt uit drie hoeken: de Uniform Commercial Code (door alle
staten ingevoerd), de Restatements van het American Law Institute (geen wet,
maar gezaghebbende herformulering van de common law) en andere uniforme
wetten. Daarnaast twee statelijke wetboeken als voorbeeld, waaronder de
Louisiana Civil Code (civil law-traditie, gemengd stelsel).

UCC-indeling (Articles en Parts) uit Cornell LII (officiële tekst van ALI/ULC);
de hoofdstukken van de Restatement (Second) of Contracts zijn die van de
uitgave van 1981 (niet online gecontroleerd). Knopen zonder bereik bevatten
elke section van hun wet. *Leerstukken* is een eigen indeling van de rechtspraak, met
als blad de leading cases uit `leading_cases.py`.
"""

US = [
    ('US-LEER', 'Leerstukken (rechtspraak)', '', [
        ('US-LEER-CONTRACTS', 'Contracts', '', [
            ('US-LEER-CONTRACTS-ASSENT', 'Assent', '', [
                ('US-Z-LUCY-ZEHMER', 'Lucy v. Zehmer', 'zaak:196 Va. 493', []),
            ]),
            ('US-LEER-CONTRACTS-CONSIDERATION', 'Consideration', '', [
                ('US-Z-HAMER-SIDWAY', 'Hamer v. Sidway', 'zaak:124 N.Y. 538', []),
                ('US-Z-STRONG-SHEFFIELD', 'Strong v. Sheffield', 'zaak:144 N.Y. 392', []),
                ('US-Z-MILLS-WYMAN', 'Mills v. Wyman', 'zaak:20 Mass. (3 Pick.) 207', []),
                ('US-Z-FIEGE-BOEHM', 'Fiege v. Boehm', 'zaak:210 Md. 352', []),
            ]),
            ('US-LEER-CONTRACTS-PROMISSORY-ESTOPPEL', 'Promissory estoppel', '', [
                ('US-Z-DRENNAN-STAR', 'Drennan v. Star Paving Co.', 'zaak:51 Cal. 2d 409', []),
                ('US-Z-HOFFMAN-RED', 'Hoffman v. Red Owl Stores, Inc.', 'zaak:26 Wis. 2d 683', []),
            ]),
            ('US-LEER-CONTRACTS-CAPACITY', 'Capacity', '', [
                ('US-Z-KIEFER-FRED', 'Kiefer v. Fred Howe Motors, Inc.', 'zaak:39 Wis. 2d 20', []),
                ('US-Z-ORTELERE-TEACHERS', "Ortelere v. Teachers' Retirement Board", 'zaak:25 N.Y.2d 196', []),
            ]),
            ('US-LEER-CONTRACTS-MISTAKE', 'Mistake', '', [
                ('US-Z-SHERWOOD-WALKER', 'Sherwood v. Walker', 'zaak:66 Mich. 568', []),
            ]),
            ('US-LEER-CONTRACTS-MISREPRESENTATION-DISCLOSURE', 'Misrepresentation and disclosure', '', [
                ('US-Z-HALPERT-ROSENTHAL', 'Halpert v. Rosenthal', 'zaak:107 R.I. 406', []),
                ('US-Z-LAIDLAW-ORGAN', 'Laidlaw v. Organ', 'zaak:15 U.S. (2 Wheat.) 178', []),
                ('US-Z-OBDE-SCHLEMEYER', 'Obde v. Schlemeyer', 'zaak:56 Wash. 2d 449', []),
            ]),
            ('US-LEER-CONTRACTS-DURESS-UNCONSCIONABILITY', 'Duress and unconscionability', '', [
                ('US-Z-AUSTIN-INSTRUMENT', 'Austin Instrument, Inc. v. Loral Corp.', 'zaak:29 N.Y.2d 124', []),
                ('US-Z-WILLIAMS-WALKERTHOMAS', 'Williams v. Walker-Thomas Furniture Co.', 'zaak:350 F.2d 445', []),
            ]),
            ('US-LEER-CONTRACTS-PUBLIC-POLICY', 'Public policy', '', [
                ('US-Z-MCCONNELL-COMMONWEALTH', 'McConnell v. Commonwealth Pictures Corp.', 'zaak:7 N.Y.2d 465', []),
                ('US-Z-TUNKL-REGENTS', 'Tunkl v. Regents of the University of California', 'zaak:60 Cal. 2d 92', []),
            ]),
            ('US-LEER-CONTRACTS-TERMS-INTERPRETATION', 'Terms and interpretation', '', [
                ('US-Z-PROCD-INC', 'ProCD, Inc. v. Zeidenberg', 'zaak:86 F.3d 1447', []),
                ('US-Z-FRIGALIMENT-IMPORTING', 'Frigaliment Importing Co. v. B.N.S. International Sales Corp.', 'zaak:190 F. Supp. 116', []),
                ('US-Z-PACIFIC-GAS', 'Pacific Gas & Electric Co. v. G. W. Thomas Drayage & Rigging Co.', 'zaak:69 Cal. 2d 33', []),
            ]),
            ('US-LEER-CONTRACTS-GOOD-FAITH', 'Good faith and implied promises', '', [
                ('US-Z-KIRKE-LA', 'Kirke La Shelle Co. v. Paul Armstrong Co.', 'zaak:263 N.Y. 79', []),
                ('US-Z-WOOD-LUCY', 'Wood v. Lucy, Lady Duff-Gordon', 'zaak:222 N.Y. 88', []),
            ]),
            ('US-LEER-CONTRACTS-CONDITIONS-PERFORMANCE', 'Conditions and performance', '', [
                ('US-Z-LUTTINGER-ROSEN', 'Luttinger v. Rosen', 'zaak:164 Conn. 45', []),
                ('US-Z-K-G', 'K & G Construction Co. v. Harris', 'zaak:223 Md. 305', []),
                ('US-Z-JACOB-YOUNGS', 'Jacob & Youngs, Inc. v. Kent', 'zaak:230 N.Y. 239', []),
            ]),
            ('US-LEER-CONTRACTS-IMPRACTICABILITY', 'Impracticability', '', [
                ('US-Z-MINERAL-PARK', 'Mineral Park Land Co. v. Howard', 'zaak:172 Cal. 289', []),
            ]),
            ('US-LEER-CONTRACTS-THIRD-PARTIES', 'Third parties and assignment', '', [
                ('US-Z-LAWRENCE-FOX', 'Lawrence v. Fox', 'zaak:20 N.Y. 268', []),
                ('US-Z-LANGEL-BETZ', 'Langel v. Betz', 'zaak:250 N.Y. 159', []),
            ]),
            ('US-LEER-CONTRACTS-DAMAGES', 'Damages', '', [
                ('US-Z-HAWKINS-MCGEE', 'Hawkins v. McGee', 'zaak:84 N.H. 114', []),
            ]),
        ]),
        ('US-LEER-AGENCY', 'Agency, partnership and employment', '', [
            ('US-LEER-AGENCY-AGENCY', 'Agency', '', [
                ('US-Z-GORTON-DOTY', 'Gorton v. Doty', 'zaak:57 Idaho 792', []),
                ('US-Z-LIND-SCHENLEY', 'Lind v. Schenley Industries, Inc.', 'zaak:278 F.2d 79', []),
            ]),
            ('US-LEER-AGENCY-PARTNERSHIP-JOINT', 'Partnership and joint ventures', '', [
                ('US-Z-MEINHARD-SALMON', 'Meinhard v. Salmon', 'zaak:249 N.Y. 458', []),
                ('US-Z-MARTIN-PEYTON', 'Martin v. Peyton', 'zaak:246 N.Y. 213', []),
            ]),
            ('US-LEER-AGENCY-EMPLOYEE-STATUS', 'Employee status', '', [
                ('US-Z-NATIONWIDE-MUTUAL', 'Nationwide Mutual Insurance Co. v. Darden', 'zaak:503 U.S. 318', []),
            ]),
        ]),
        ('US-LEER-TORTS', 'Torts', '', [
            ('US-LEER-TORTS-DUTY-PROXIMATE', 'Duty and proximate cause', '', [
                ('US-Z-PALSGRAF-LONG', 'Palsgraf v. Long Island Railroad Co.', 'zaak:248 N.Y. 339', []),
                ('US-Z-ROWLAND-CHRISTIAN', 'Rowland v. Christian', 'zaak:69 Cal. 2d 108', []),
                ('US-Z-DILLON-LEGG', 'Dillon v. Legg', 'zaak:68 Cal. 2d 728', []),
            ]),
            ('US-LEER-TORTS-PRODUCTS-LIABILITY', 'Products liability', '', [
                ('US-Z-MACPHERSON-BUICK', 'MacPherson v. Buick Motor Co.', 'zaak:217 N.Y. 382', []),
                ('US-Z-GREENMAN-YUBA', 'Greenman v. Yuba Power Products, Inc.', 'zaak:59 Cal. 2d 57', []),
            ]),
            ('US-LEER-TORTS-CAUSATION-MULTIPLE', 'Causation and multiple tortfeasors', '', [
                ('US-Z-SUMMERS-TICE', 'Summers v. Tice', 'zaak:33 Cal. 2d 80', []),
                ('US-Z-SINDELL-ABBOTT', 'Sindell v. Abbott Laboratories', 'zaak:26 Cal. 3d 588', []),
                ('US-Z-AMERICAN-MOTORCYCLE', "American Motorcycle Ass'n v. Superior Court", 'zaak:20 Cal. 3d 578', []),
            ]),
            ('US-LEER-TORTS-COMPARATIVE-NEGLIGENCE', 'Comparative negligence', '', [
                ('US-Z-LI-YELLOW', 'Li v. Yellow Cab Co.', 'zaak:13 Cal. 3d 804', []),
            ]),
            ('US-LEER-TORTS-STRICT-VICARIOUS', 'Strict and vicarious liability', '', [
                ('US-Z-INDIANA-HARBOR', 'Indiana Harbor Belt Railroad Co. v. American Cyanamid Co.', 'zaak:916 F.2d 1174', []),
                ('US-Z-IRA-S', 'Ira S. Bushey & Sons, Inc. v. United States', 'zaak:398 F.2d 167', []),
            ]),
            ('US-LEER-TORTS-INTENTIONAL-INTERFERENCE', 'Intentional interference', '', [
                ('US-Z-TUTTLE-BUCK', 'Tuttle v. Buck', 'zaak:107 Minn. 145', []),
            ]),
        ]),
        ('US-LEER-RESTITUTION', 'Restitution', '', [
            ('US-LEER-RESTITUTION-MISTAKEN-PAYMENT', 'Mistaken payment', '', [
                ('US-Z-BANQUE-WORMS', 'Banque Worms v. BankAmerica International', 'zaak:77 N.Y.2d 362', []),
            ]),
            ('US-LEER-RESTITUTION-BENEFITS-CONFERRED', 'Benefits conferred', '', [
                ('US-Z-OLWELL-NYE', 'Olwell v. Nye & Nissen Co.', 'zaak:26 Wash. 2d 282', []),
                ('US-Z-BAILEY-WEST', 'Bailey v. West', 'zaak:105 R.I. 61', []),
                ('US-Z-COTNAM-WISDOM', 'Cotnam v. Wisdom', 'zaak:83 Ark. 601', []),
                ('US-Z-BRITTON-TURNER', 'Britton v. Turner', 'zaak:6 N.H. 481', []),
            ]),
        ]),
        ('US-LEER-PROPERTY', 'Property', '', [
            ('US-LEER-PROPERTY-POSSESSION-FINDERS', 'Possession and finders', '', [
                ('US-Z-PIERSON-POST', 'Pierson v. Post', 'zaak:3 Cai. 175', []),
                ('US-Z-ANDERSON-GOULDBERG', 'Anderson v. Gouldberg', 'zaak:51 Minn. 294', []),
                ('US-Z-MCAVOY-MEDINA', 'McAvoy v. Medina', 'zaak:93 Mass. (11 Allen) 548', []),
            ]),
            ('US-LEER-PROPERTY-ADVERSE-POSSESSION', 'Adverse possession and limitation', '', [
                ('US-Z-VAN-VALKENBURGH', 'Van Valkenburgh v. Lutz', 'zaak:304 N.Y. 95', []),
                ('US-Z-OKEEFFE-SNYDER', "O'Keeffe v. Snyder", 'zaak:83 N.J. 478', []),
            ]),
            ('US-LEER-PROPERTY-OWNERSHIP-CONVERSION', 'Ownership and conversion', '', [
                ('US-Z-JACQUE-STEENBERG', 'Jacque v. Steenberg Homes, Inc.', 'zaak:209 Wis. 2d 605', []),
                ('US-Z-MOORE-REGENTS', 'Moore v. Regents of the University of California', 'zaak:51 Cal. 3d 120', []),
            ]),
            ('US-LEER-PROPERTY-ACCESSION-FIXTURES', 'Accession and fixtures', '', [
                ('US-Z-WETHERBEE-GREEN', 'Wetherbee v. Green', 'zaak:22 Mich. 311', []),
                ('US-Z-TEAFF-HEWITT', 'Teaff v. Hewitt', 'zaak:1 Ohio St. 511', []),
            ]),
            ('US-LEER-PROPERTY-ESTATES-COOWNERSHIP', 'Estates and co-ownership', '', [
                ('US-Z-MELMS-PABST', 'Melms v. Pabst Brewing Co.', 'zaak:104 Wis. 7', []),
                ('US-Z-DELFINO-VEALENCIS', 'Delfino v. Vealencis', 'zaak:181 Conn. 533', []),
            ]),
            ('US-LEER-PROPERTY-EASEMENTS', 'Easements', '', [
                ('US-Z-WILLARD-FIRST', 'Willard v. First Church of Christ, Scientist', 'zaak:7 Cal. 3d 473', []),
            ]),
            ('US-LEER-PROPERTY-LANDLORD-TENANT', 'Landlord and tenant', '', [
                ('US-Z-JAVINS-FIRST', 'Javins v. First National Realty Corp.', 'zaak:428 F.2d 1071', []),
            ]),
            ('US-LEER-PROPERTY-MORTGAGES', 'Mortgages', '', [
                ('US-Z-MURPHY-FINANCIAL', 'Murphy v. Financial Development Corp.', 'zaak:126 N.H. 536', []),
            ]),
            ('US-LEER-PROPERTY-GIFTS-BAILMENT', 'Gifts and bailment', '', [
                ('US-Z-GRUEN-GRUEN', 'Gruen v. Gruen', 'zaak:68 N.Y.2d 48', []),
                ('US-Z-PEET-ROTH', 'Peet v. Roth Hotel Co.', 'zaak:191 Minn. 151', []),
            ]),
        ]),
        ('US-LEER-LIMITATION', 'Limitation and set-off', '', [
            ('US-LEER-LIMITATION-STATUTES-LIMITATION', 'Statutes of limitation and repose', '', [
                ('US-Z-AMERICAN-PIPE', 'American Pipe & Construction Co. v. Utah', 'zaak:414 U.S. 538', []),
                ('US-Z-CHASE-SECURITIES', 'Chase Securities Corp. v. Donaldson', 'zaak:325 U.S. 304', []),
                ('US-Z-CTS-CORP', 'CTS Corp. v. Waldburger', 'zaak:573 U.S. 1', []),
            ]),
            ('US-LEER-LIMITATION-SETOFF', 'Set-off', '', [
                ('US-Z-CITIZENS-BANK', 'Citizens Bank of Maryland v. Strumpf', 'zaak:516 U.S. 16', []),
            ]),
        ]),
        ('US-LEER-PERSONS', 'Persons, family and associations', '', [
            ('US-LEER-PERSONS-MARRIAGE', 'Marriage', '', [
                ('US-Z-OBERGEFELL-HODGES', 'Obergefell v. Hodges', 'zaak:576 U.S. 644', []),
            ]),
            ('US-LEER-PERSONS-PARENTAGE-CUSTODY', 'Parentage and custody', '', [
                ('US-Z-JOHNSON-CALVERT', 'Johnson v. Calvert', 'zaak:5 Cal. 4th 84', []),
                ('US-Z-TROXEL-GRANVILLE', 'Troxel v. Granville', 'zaak:530 U.S. 57', []),
            ]),
            ('US-LEER-PERSONS-DOMICILE', 'Domicile', '', [
                ('US-Z-MAS-PERRY', 'Mas v. Perry', 'zaak:489 F.2d 1396', []),
            ]),
            ('US-LEER-PERSONS-ASSOCIATIONS-CHARITABLE', 'Associations and charitable corporations', '', [
                ('US-Z-UNITED-MINE', 'United Mine Workers of America v. Coronado Coal Co.', 'zaak:259 U.S. 344', []),
                ('US-Z-TRUSTEES-DARTMOUTH', 'Trustees of Dartmouth College v. Woodward', 'zaak:17 U.S. (4 Wheat.) 518', []),
            ]),
        ]),
    ]),
    ('US-UCC', 'Uniform Commercial Code (ALI/ULC; in alle staten ingevoerd, Louisiana deels)', '', [
        ('US-UCC-1', 'Article 1 · General Provisions', '§§ 1-101–1-310', [
            ('US-UCC-1-1', 'Part 1 · General Provisions', '§§ 1-101–1-108', []),
            ('US-UCC-1-2', 'Part 2 · General Definitions and Principles of Interpretation', '§§ 1-201–1-206', []),
            ('US-UCC-1-3', 'Part 3 · Territorial Applicability and General Rules', '§§ 1-301–1-310', []),
        ]),
        ('US-UCC-2', 'Article 2 · Sales', '§§ 2-101–2-725', [
            ('US-UCC-2-1', 'Part 1 · Short Title, General Construction and Subject Matter', '§§ 2-101–2-107', []),
            ('US-UCC-2-2', 'Part 2 · Form, Formation and Readjustment of Contract', '§§ 2-201–2-210', []),
            ('US-UCC-2-3', 'Part 3 · General Obligation and Construction of Contract', '§§ 2-301–2-328', []),
            ('US-UCC-2-4', 'Part 4 · Title, Creditors and Good Faith Purchasers', '§§ 2-401–2-403', []),
            ('US-UCC-2-5', 'Part 5 · Performance', '§§ 2-501–2-515', []),
            ('US-UCC-2-6', 'Part 6 · Breach, Repudiation and Excuse', '§§ 2-601–2-616', []),
            ('US-UCC-2-7', 'Part 7 · Remedies', '§§ 2-701–2-725', []),
        ]),
        ('US-UCC-3', 'Article 3 · Negotiable Instruments', '§§ 3-101–3-605', [
            ('US-UCC-3-1', 'Part 1 · General Provisions and Definitions', '§§ 3-101–3-119', []),
            ('US-UCC-3-2', 'Part 2 · Negotiation, Transfer, and Indorsement', '§§ 3-201–3-207', []),
            ('US-UCC-3-3', 'Part 3 · Enforcement of Instruments', '§§ 3-301–3-312', []),
            ('US-UCC-3-4', 'Part 4 · Liability of Parties', '§§ 3-401–3-420', []),
            ('US-UCC-3-5', 'Part 5 · Dishonor', '§§ 3-501–3-505', []),
            ('US-UCC-3-6', 'Part 6 · Discharge and Payment', '§§ 3-601–3-605', []),
        ]),
        ('US-UCC-9', 'Article 9 · Secured Transactions', '§§ 9-101–9-709', [
            ('US-UCC-9-1', 'Part 1 · General Provisions', '§§ 9-101–9-110', []),
            ('US-UCC-9-2', 'Part 2 · Effectiveness of Security Agreement; Attachment of Security Interest; Rights of Parties to Security Agreement', '§§ 9-201–9-210', []),
            ('US-UCC-9-3', 'Part 3 · Perfection and Priority', '§§ 9-301–9-342', []),
            ('US-UCC-9-4', 'Part 4 · Rights of Third Parties', '§§ 9-401–9-409', []),
            ('US-UCC-9-5', 'Part 5 · Filing', '§§ 9-501–9-527', []),
            ('US-UCC-9-6', 'Part 6 · Default', '§§ 9-601–9-628', []),
            ('US-UCC-9-7', 'Part 7 · Transition', '§§ 9-701–9-709', []),
        ]),
    ], 'UCC'),
    ('US-REST', 'Restatements of the Law (American Law Institute)', '', [
        ('US-REST2K', 'Restatement (Second) of Contracts (1981)', '§§ 1–385', [
            ('US-REST2K-1', 'Chapter 1 · Meaning of Terms', '§§ 1–8', []),
            ('US-REST2K-2', 'Chapter 2 · Formation of Contracts—Parties and Capacity', '§§ 9–16', []),
            ('US-REST2K-3', 'Chapter 3 · Formation of Contracts—Mutual Assent', '§§ 17–70', []),
            ('US-REST2K-4', 'Chapter 4 · Formation of Contracts—Consideration', '§§ 71–109', []),
            ('US-REST2K-5', 'Chapter 5 · The Statute of Frauds', '§§ 110–150', []),
            ('US-REST2K-6', 'Chapter 6 · Mistake', '§§ 151–158', []),
            ('US-REST2K-7', 'Chapter 7 · Misrepresentation, Duress and Undue Influence', '§§ 159–177', []),
            ('US-REST2K-8', 'Chapter 8 · Unenforceability on Grounds of Public Policy', '§§ 178–199', []),
            ('US-REST2K-9', 'Chapter 9 · The Scope of Contractual Obligations', '§§ 200–230', []),
            ('US-REST2K-10', 'Chapter 10 · Performance and Non-Performance', '§§ 231–260', []),
            ('US-REST2K-11', 'Chapter 11 · Impracticability of Performance and Frustration of Purpose', '§§ 261–272', []),
            ('US-REST2K-12', 'Chapter 12 · Discharge by Assent or Alteration', '§§ 273–287', []),
            ('US-REST2K-13', 'Chapter 13 · Joint and Several Promisors and Promisees', '§§ 288–301', []),
            ('US-REST2K-14', 'Chapter 14 · Contract Beneficiaries', '§§ 302–315', []),
            ('US-REST2K-15', 'Chapter 15 · Assignment and Delegation', '§§ 316–343', []),
            ('US-REST2K-16', 'Chapter 16 · Remedies', '§§ 344–385', []),
        ], 'Rest. 2d Contracts'),
        ('US-REST2T', 'Restatement (Second) of Torts (1965–1979)', '', [], 'Rest. 2d Torts'),
        ('US-REST3PEH', 'Restatement (Third) of Torts: Liability for Physical and Emotional Harm', '', [], 'Rest. 3d Torts: PEH'),
        ('US-REST3PL', 'Restatement (Third) of Torts: Products Liability (1998)', '', [], 'Rest. 3d Torts: Prod. Liab.'),
        ('US-REST3AP', 'Restatement (Third) of Torts: Apportionment of Liability (2000)', '', [], 'Rest. 3d Torts: Apport.'),
        ('US-REST3R', 'Restatement (Third) of Restitution and Unjust Enrichment (2011)', '', [], 'Rest. 3d Restitution'),
        ('US-REST3AG', 'Restatement (Third) of Agency (2006)', '', [], 'Rest. 3d Agency'),
        ('US-REST3W', 'Restatement (Third) of Property: Wills and Other Donative Transfers', '', [], 'Rest. 3d Property: Wills'),
        ('US-REST3TR', 'Restatement (Third) of Trusts', '', [], 'Rest. 3d Trusts'),
    ]),
    ('US-UNIFORM', 'Andere uniforme wetten (Uniform Law Commission)', '', [
        ('US-UPC', 'Uniform Probate Code', '', [], 'UPC'),
        ('US-UMDA', 'Uniform Marriage and Divorce Act', '', [], 'UMDA'),
        ('US-UPA', 'Uniform Parentage Act (2017)', '', [], 'UPA 2017'),
        ('US-RUPA', 'Revised Uniform Partnership Act', '', [], 'RUPA'),
        ('US-RULLCA', 'Revised Uniform Limited Liability Company Act', '', [], 'RULLCA'),
    ]),
    ('US-STATE', 'Statelijke codificaties (voorbeelden)', '', [
        ('US-CALCIV', 'California Civil Code (1872, Field Code)', '', [], 'Cal. Civ. Code'),
        ('US-CALFAM', 'California Family Code', '', [], 'Cal. Fam. Code'),
        ('US-LACC', 'Louisiana Civil Code (gemengd stelsel, civil law-traditie)', '', [], 'La. C.C.'),
    ]),
    ('US-FED', 'Federaal recht (U.S. Code)', '', [
        ('US-USC11', 'Title 11 · Bankruptcy', '', [], '11 U.S.C.'),
        ('US-USC15', 'Title 15 · Commerce and Trade (o.a. Magnuson-Moss Warranty Act)', '', [], '15 U.S.C.'),
    ]),
]
