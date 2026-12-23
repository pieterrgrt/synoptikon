"""RVE: verdragen van de Raad van Europa, uit de verdragenreeks van het Basiswettenbestand (BWBV).

Id = `cets/<nummer>` voor de Engelse tekst, `cets/<nummer>.fr` voor de Franse. Welk BWBV-verdrag daarbij hoort, staat in `TABEL`. Dezelfde tekst staat ook onder stelsel NL; daar hoort het verdrag bij het Nederlandse recht, hier bij
de Raad van Europa. De partijen en voorbehouden schrijft `bwbv.importeer_partijen` bij beide.

De site van het Treaty Office (coe.int, rm.coe.int) weigert geautomatiseerde verzoeken en wordt niet bevraagd.

`TABEL` heeft per regel: CETS-nummer | datum van ondertekening | Engelse titel | nummer in de Verdragenbank | BWBV-id |
talen naast het Nederlands. Nummer en datum komen uit Wikidata (eigenschap P3968, CC0, 23-12-2026), net als de meeste
titels; in die lijst ontbreken 3, 4, 6, 7, 8 en 11. Een koppeling met een BWBV-id is alleen gelegd als titel én datum
uit de slotformule van de verdragstekst overeenkomen (153 van de 233); de andere verdragen staan niet in het BWB en
tellen alleen mee in de noemer van de dekking. Een nieuw verdrag voeg je met de hand toe: een paar per jaar.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from textwrap import shorten

from . import Artikel, Geparseerd, bwb
from .http import client

TABEL = """
001|1949-05-05|Statute of the Council of Europe|007294|BWBV0005506|en
002|1949-09-02|General Agreement on Privileges and Immunities of the Council of Europe|007408|BWBV0005781|en
005|1950-11-04|Convention for the Protection of Human Rights and Fundamental Freedoms|005132|BWBV0001000|en
009|1952-03-20|Protocol to the Convention for the Protection of Human Rights and Fundamental Freedoms|005133|BWBV0001001|en
010|1952-11-06|Protocol to the General Agreement on Privileges and Immunities of the Council of Europe|007919|BWBV0005552|en
012|1953-12-11|European Interim Agreement on Social Security Schemes Relating to Old Age, Invalidity and Survivors|007957|BWBV0005091|en
012A|1953-12-11|Protocol to the European Interim Agreement on Social Security Schemes Relating to Old Age, Invalidity and Survivors|007958|BWBV0005317|en
013|1953-12-11|European Interim Agreement on Social Security other than Schemes for Old Age, Invalidity and Survivors|007954|BWBV0005094|en
013A|1953-12-11|Protocol to the European Interim Agreement on Social Security other than Schemes for Old Age, Invalidity and Survivors|007955|BWBV0005309|en
014|1953-12-11|European Convention on Social and Medical Assistance|007270|BWBV0005096|en
014A|1953-12-11|Protocol to the European Convention on Social and Medical Assistance|008199|BWBV0005315|en
015|1953-12-11|European Convention on the Equivalence of Diplomas leading to Admission to Universities|007956|BWBV0005097|en
016|1953-12-11|European Convention relating to the Formalities required for Patent Applications|||
017|1954-12-19|European Convention on the International Classification of Patents for Invention|||
018|1954-12-19|European Cultural Convention|007330|BWBV0005098|en
019|1955-12-13|European Convention on Establishment|007519|BWBV0005225|en
020|1955-12-13|Agreement on the Exchange of War Cripples between Member Countries of the Council of Europe with a view to Medical Treatment|007520|BWBV0005100|en
021|1956-12-15|European Convention on the Equivalence of Periods of University Study|007737|BWBV0005357|en
022|1956-12-15|Second Protocol to the General Agreement on Privileges and Immunities of the Council of Europe|007738|BWBV0005576|en
023|1957-04-29|European Convention for the Peaceful Settlement of Disputes|006823|BWBV0005102|en
024|1957-12-13|European Convention on Extradition|006827|BWBV0001010|en
025|1957-12-13|European Agreement on Regulations governing the Movement of Persons between Member States of the Council of Europe|008588|BWBV0004804|en
026|1958-12-15|European Agreement on the Exchange of Therapeutic Substances of Human Origin|006844|BWBV0005318|en
027|1958-12-15|European Agreement concerning Programme Exchanges by means of Television Films|006842|BWBV0005104|en
028|1959-03-06|Third Protocol to the General Agreement on Privileges and Immunities of the Council of Europe|006928|BWBV0005277|en
029|1959-04-20|European Convention on Compulsory Insurance against Civil Liability in respect of Motor Vehicles|||
030|1959-04-20|European Convention on Mutual Assistance in Criminal Matters|006930|BWBV0001009|en
031|1959-04-20|European Agreement on the Abolition of Visas for Refugees|008776|BWBV0005106|en
032|1959-12-14|European Convention on the Academic Recognition of University Qualifications|006927|BWBV0005307|en
033|1960-04-28|Agreement on the Temporary Importation, free of duty, of Medical, Surgical and Laboratory Equipment for use on free loan in Hospitals and other Medical Institutions for purposes of Diagnosis or Treatment|007742|BWBV0005107|en
034|1960-06-22|European Agreement on the Protection of Television Broadcasts|||
035|1961-10-18|European Social Charter|009053|BWBV0001021|en
036|1961-12-16|Fourth Protocol to the General Agreement on Privileges and Immunities of the Council of Europe|009072|BWBV0004574|en
037|1961-12-16|European Agreement on Travel by Young Persons on Collective Passports between the Member Countries of the Council of Europe|009073|BWBV0004570|en
038|1962-05-14|European Agreement on Mutual Assistance in the matter of Special Medical Treatments and Climatic Facilities|||
039|1962-05-14|European Agreement on the Exchanges of Blood-Grouping Reagents|009106|BWBV0004573|en
040|1962-12-17|Agreement between the Member States of the Council of Europe on the issue to Military and Civilian War-Disabled of an International Book of Vouchers for the repair of Prosthetic and Orthopaedic Appliances|004695|BWBV0004540|en
041|1962-12-17|Convention on the Liability of Hotel-keepers concerning the Property of their Guests|||
042|1962-12-17|Agreement relating to Application of the European Convention on International Commercial Arbitration|||
043|1963-05-06|Convention on the Reduction of Cases of Multiple Nationality and on Military Obligations in Cases of Multiple Nationality|004633|BWBV0004452|en
044|1963-05-06|Protocol 2 to the European Convention on Human Rights|||
045|1963-05-06|Protocol 3 to the European Convention on Human Rights|||
046|1963-09-16|Protocol No. 4 to the Convention for the Protection of Human Rights and Fundamental Freedoms|004582|BWBV0001029|en
047|1963-11-27|Convention on the Unification of Certain Points of Substantive Law on Patents for Invention|004573|BWBV0004539|en
048|1964-04-16|European Code of Social Security|004525|BWBV0004465|en
048A|1964-04-16|Protocol to the European Code of Social Security|004527|BWBV0004541|en
049|1964-06-03|Protocol to the European Convention on the Equivalence of Diplomas leading to Admission to Universities|004477|BWBV0004548|en
050|1964-07-22|Convention on the Elaboration of a European Pharmacopoeia|004439|BWBV0004454|en
051|1964-11-30|European Convention on the Supervision of Conditionally Sentenced or Conditionally Released Offenders|004340|BWBV0004551|en
052|1964-11-30|European Convention on the Punishment of Road Traffic Offences|||
053|1965-01-22|European Agreement for the Prevention of Broadcasts transmitted from Stations outside National Territories|004350|BWBV0004560|en
054|1965-01-22|Protocol to the European Agreement on the Protection of Television Broadcasts|||
055|1966-01-20|Protocol 5 to the European Convention on Human Rights|||
056|1966-01-20|European Convention providing a Uniform Law on Arbitration|||
057|1966-01-20|European Convention on Establishment of Companies|||
058|1967-04-24|European Convention on the Adoption of Children|||
059|1967-10-25|European Agreement on the Instruction and Education of Nurses|||
060|1967-12-11|European Convention on Foreign Money Liabilities|||
061|1967-12-11|European Convention on Consular Functions|||
061A|1967-12-11|Protocol to the European Convention on Consular Functions concerning the Protection of Refugees|||
061B|1967-12-11|Protocol to the European Convention on Consular Functions relating to Consular Functions in respect of Civil Aircraft|||
062|1968-06-07|European Convention on Information on Foreign Law|003137|BWBV0004561|en
063|1968-06-07|European Convention on the Abolition of Legalisation of Documents executed by Diplomatic Agents or Consular Officers|003138|BWBV0004597|en
064|1968-09-16|European Agreement on the Restriction of the Use of certain Detergents in Washing and Cleaning Products|003162|BWBV0004445|en
065|1968-12-13|European Convention for the Protection of Animals during International Transport|003197|BWBV0004567|en
066|1969-05-06|European Convention on the Protection of the Archaeological Heritage|||
067|1969-05-06|European Agreement relating to Persons participating in Proceedings of the European Commission and Court of Human Rights|003024|BWBV0004505|en
068|1969-11-24|European Agreement on Au Pair Placement|||
069|1969-12-12|European Agreement on continued Payment of Scholarships to students studying abroad|003099|BWBV0004441|en
070|1970-05-28|European Convention on the International Validity of Criminal Judgments|002925|BWBV0001038|en
071|1970-05-28|European Convention on the Repatriation of Minors|||
072|1970-05-28|Convention relating to Stops on Bearer Securities in International Circulation|||
073|1972-05-15|European Convention on the Transfer of Proceedings in Criminal Matters|002636|BWBV0001035|en
074|1972-05-16|European Convention on State Immunity|002638|BWBV0003721|en
074A|1972-05-16|Additional Protocol to the European Convention on State Immunity|002639|BWBV0004926|en
075|1972-05-16|European Convention on the Place of Payment of Money Liabilities|||
076|1972-05-16|European Convention on the Calculation of Time-Limits|||
077|1972-05-16|Convention on the Establishment of a Scheme of Registration of Wills|002642|BWBV0003945|en
078|1972-12-14|European Convention on Social Security|002711|BWBV0003473|en
078A|1972-12-14|Supplementary Agreement for the Application of the European Convention on Social Security|002712|BWBV0004901|en
079|1973-05-14|European Convention on Civil Liability for Damage caused by Motor Vehicles|||
080|1973-10-26|Agreement on the Transfer of Corpses|002388|BWBV0003954|en
081|1974-01-14|Additional Protocol to the Protocol to the European Agreement on the Protection of Television Broadcasts|||
082|1974-01-25|European Convention on the Non-Applicability of Statutory Limitation to Crimes against Humanity and War Crimes|002457|BWBV0003956|en
083|1974-05-06|European Convention on the Social Protection of Farmers|002270|BWBV0003957|en
084|1974-09-17|European Agreement on the Exchange of Tissue-Typing Reagents|002313|BWBV0004016|en
085|1975-10-15|European Convention on the Legal Status of Children born out of Wedlock|||
086|1975-10-15|Additional Protocol to the European Convention on Extradition|002093|BWBV0001025|en
087|1976-03-10|European Convention for the Protection of Animals kept for Farming Purposes|001709|BWBV0003479|en
088|1976-06-03|European Convention on the International Effects of Deprivation of the Right to Drive a Motor Vehicle|||
089|1976-06-24|Additional Protocol to the European Agreement on the Exchange of Tissue-Typing Reagents|001765|BWBV0004846|en
090|1977-01-27|European Convention on the Suppression of Terrorism|000973|BWBV0001034|en
091|1977-01-27|European Convention on Products Liability in regard to Personal Injury and Death|||
092|1977-01-27|European Agreement on the Transmission of Applications for Legal Aid|000975|BWBV0003985|en
093|1977-11-24|European Convention on the Legal Status of Migrant Workers|001057|BWBV0001031|en
094|1977-11-24|European Convention on the Service Abroad of Documents relating to Administrative Matters|||
095|1977-11-24|Protocol amending the Convention on the Reduction of Cases of Multiple Nationality and Military Obligations in Cases of Multiple Nationality|||
096|1977-11-24|Additional Protocol to the Convention on the Reduction of Cases of Multiple Nationality and Military Obligations in Cases of Multiple Nationality|001054|BWBV0003815|en
097|1978-03-15|Additional Protocol to the European Convention on Information on Foreign Law|000880|BWBV0003809|en
098|1978-03-17|Second Additional Protocol to the European Convention on Extradition|000883|BWBV0001026|en
099|1978-03-17|Additional Protocol to the European Convention on Mutual Assistance in Criminal Matters|000882|BWBV0001027|en
100|1978-03-15|European Convention on the Obtaining Abroad of Information and Evidence in Administrative Matters|||
101|1978-06-28|European Convention on the Control of the Acquisition and Possession of Firearms by Individuals|000908|BWBV0003988|en
102|1979-05-10|European Convention for the Protection of Animals for Slaughter|000849|BWBV0003992|en
103|1979-05-10|Additional Protocol to the European Convention for the Protection of Animals during International Transport|000848|BWBV0004568|en
104|1979-09-19|Convention on the Conservation of European Wildlife and Natural Habitats|000756|BWBV0003485|en
105|1980-05-20|European Convention on Recognition and Enforcement of Decisions Concerning Custody of Children and on Restoration of Custody of Children|000644|BWBV0003995|en
106|1980-05-21|European Outline Convention on Transfrontier Co-operation between Territorial Communities or Authorities|000646|BWBV0004011|en
107|1980-10-16|European Agreement on Transfer of Responsibility for Refugees|000687|BWBV0003972|en
108|1981-01-28|Convention for the Protection of Individuals with regard to Automatic Processing of Personal Data|000507|BWBV0002783|en
109|1983-01-01|Additional Protocol to the European Agreement on the Exchange of Therapeutic Substances of Human Origin|000182|BWBV0002618|en
110|1983-01-01|Additional Protocol to the Agreement on the Temporary Importation, free of duty, of Medical, Surgical and Laboratory Equipment for Use on free loan in Hospitals and other Medical Institutions for Purposes of Diagnosis or Treatment|000183|BWBV0002779|en
111|1983-01-01|Additional Protocol to the European Agreement on the Exchanges of Blood-Grouping Reagents|000184|BWBV0002620|en
112|1983-03-21|Convention on the Transfer of Sentenced Persons|000206|BWBV0001039|en
113|1983-03-21|Additional Protocol to the Protocol to the European Agreement on the Protection of Television Broadcasts|||
114|1983-04-28|Protocol No. 6 to the Convention for the Protection of Human Rights and Fundamental Freedoms concerning the Abolition of the Death Penalty|000219|BWBV0001037|en
115|1983-10-25|Protocol amending the European Agreement on the Restriction of the Use of certain Detergents in Washing and Cleaning Products|||
116|1983-11-24|European Convention on the Compensation of Victims of Violent Crimes|000291|BWBV0002622|en
117|1984-11-22|Protocol No. 7 to the Convention for the Protection of Human Rights and Fundamental Freedoms|000170|BWBV0006339|en
118|1985-03-19|Protocol 8 to the European Convention on Human Rights|||
119|1985-06-23|European Convention on Offences relating to Cultural Property|||
120|1985-08-19|European Convention on Spectator Violence and Misbehaviour at Sports Events and in particular at Football Matches|||
121|1985-10-03|Convention for the protection of the architectural heritage of Europe|000004|BWBV0002624|en
122|1985-10-15|European Charter of Local Self-Government|000006|BWBV0002625|en
123|1986-03-18|European Convention for the Protection of Vertebrate Animals used for Experimental and other Scientific Purposes|000314|BWBV0002789|en
124|1986-04-24|European Convention on the Recognition of the Legal Personality of International Non-Governmental Organizations|000320|BWBV0002875|en
125|1987-11-13|European Convention for the Protection of Pet Animals|002001|BWBV0006923|en
126|1987-11-26|European Convention for the Prevention of Torture and Inhuman or Degrading Treatment or Punishment|002005|BWBV0002785|en
127|1988-01-25|Convention on Mutual Administrative Assistance in Tax Matters|002221|BWBV0005131|en
128|1988-05-05|Additional Protocol to the European Social Charter|002850|BWBV0001057|en
129|1988-05-26|Arrangement for the Application of the European Agreement of 17 October 1980 concerning the Provision of Medical Care to Persons during Temporary Residence|||
130|1989-04-20|Convention on Insider Trading|003799|BWBV0002781|en
131|1989-04-20|Third Additional Protocol to the Protocol to the European Agreement on the Protection of Television Broadcasts|||
132|1989-05-05|European Convention on Transfrontier Television|||
133|1989-09-11|Protocol to the Convention on Insider Trading|||
134|1989-11-16|Protocol to the Convention on the Elaboration of a European Pharmacopoeia|003899|BWBV0004550|en
135|1989-11-16|Anti-Doping Convention|003898|BWBV0004757|en
136|1990-06-05|European Convention on Certain International Aspects of Bankruptcy|||
137|1990-06-18|Fifth Protocol to the General Agreement on Privileges and Immunities of the Council of Europe|||
138|1990-11-06|European Convention on the General Equivalence of Periods of University Study|004287|BWBV0002636|en
139|1990-11-06|European Code of Social Security (Revised)|004307|BWBV0004546|en
140|1990-11-06|Protocol 9 to the European Convention on Human Rights|||
141|1990-11-08|Convention on Laundering, Search, Seizure and Confiscation of the Proceeds from Crime|004283|BWBV0002638|en
142|1991-10-21|Protocol amending the European Social Charter|004792|BWBV0001087|en
143|1992-01-16|European Convention on the Protection of the Archaeological Heritage (Revised)|004858|BWBV0002031|en
144|1992-02-05|Convention on the Participation of Foreigners in Public Life at Local Level|004866|BWBV0001275|en
145|1992-02-06|Protocol of Amendment to the European Convention for the Protection of Animals kept for Farming Purposes|||
146|1992-03-25|Protocol 10 to the European Convention on Human Rights|||
147|1992-10-02|European Convention on Cinematographic Co-production|005097|BWBV0001179|en
148|1992-11-05|European Charter for Regional or Minority Languages|005113|BWBV0001223|fr
149|1993-02-02|Second Protocol amending the Convention on the Reduction of Cases of Multiple Nationality and Military Obligations in Cases of Multiple Nationality|||
150|1993-06-21|Convention on Civil Liability for Damage resulting from Activities Dangerous to the Environment|||
151|1993-11-04|Protocol No. 1 to the European Convention for the Prevention of Torture and Inhuman or Degrading Treatment or Punishment|||
152|1993-11-04|Protocol No. 2 to the European Convention for the Prevention of Torture and Inhuman or Degrading Treatment or Punishment|||
153|1994-05-11|European Convention relating to questions on Copyright Law and Neighbouring Rights in the Framework of Transfrontier Broadcasting by Satellite|||
154|1994-05-11|Protocol to the European Convention on Social Security|||
155|1994-05-11|Protocol No. 11 to the Convention for the Protection of Human Rights and Fundamental Freedoms, restructuring the control machinery established thereby|005433|BWBV0001271|en
156|1995-01-31|Agreement on Illicit Traffic by Sea, implementing Article 17 of the United Nations Convention against Illicit Traffic in Narcotic Drugs and Psychotropic Substances|006038|BWBV0004141|en
157|1995-02-01|Framework Convention for the Protection of National Minorities|006015|BWBV0001714|en
158|1995-11-09|Additional Protocol to the European Social Charter Providing for a System of Collective Complaints|006815|BWBV0001801|en
159|1995-11-09|Additional Protocol to the European Outline Convention on Transfrontier Co-operation between Territorial Communities or Authorities|006811|BWBV0001289|en
160|1996-01-25|European Convention on the Exercise of Children's Rights|||
161|1996-03-05|European Agreement relating to persons participating in proceedings of the European Court of Human Rights|007003|BWBV0001270|en
162|1996-03-05|Sixth Protocol to the General Agreement on Privileges and Immunities of the Council of Europe|007004|BWBV0001269|en
163|1996-05-03|European Social Charter (Revised)|007204|BWBV0001800|en
164|1997-04-04|Convention for the Protection of Human Rights and Dignity of the Human Being with regard to the Application of Biology and Medicine|007831|BWBV0005627|en
165|1997-04-11|Convention on the Recognition of Qualifications concerning Higher Education in the European Region|007848|BWBV0002946|en
166|1997-11-06|European Convention on Nationality|008154|BWBV0001475|en
167|1997-12-18|Additional Protocol to the Convention on the Transfer of Sentenced Persons|008209|BWBV0001542|en
168|1998-01-12|Additional Protocol to the Convention for the Protection of Human Rights and Dignity of the Human Being with regard to the Application of Biology and Medicine, on the Prohibition of Cloning Human Beings|008367|BWBV0006340|en
169|1998-05-05|Protocol No. 2 to the European Outline Convention on Transfrontier Co-operation between Territorial Communities or Authorities concerning interterritorial co-operation|008655|BWBV0001410|en
170|1998-06-22|Protocol of Amendment to the European Convention for the Protection of Vertebrate Animals used for Experimental and other Scientific Purposes|||
171|1998-10-01|Protocol amending the European Convention on Transfrontier Television|||
172|1998-11-04|Convention on the Protection of the Environment through Criminal Law|||
173|1999-01-27|Criminal Law Convention on Corruption|009128|BWBV0001532|en
174|1999-11-04|Civil Law Convention on Corruption|009249|BWBV0002863|en
175|2000-05-11|European Convention on the Promotion of a Transnational Long-Term Voluntary Service for Young People|||
176|2000-10-20|European Landscape Convention|009347|BWBV0001748|en
177|2000-11-04|Protocol No. 12 to the Convention for the Protection of Human Rights and Fundamental Freedoms|009353|BWBV0001676|en
178|2001-01-24|European Convention on the Legal Protection of Services based on, or consisting of, Conditional Access|009373|BWBV0001624|en
179|2001-10-04|Additional Protocol to the European Agreement on the Transmission of Applications for Legal Aid|||
180|2001-10-04|Convention on Information and Legal Co-operation concerning "Information Society Services"|||
181|2001-11-08|Additional Protocol to the Convention for the Protection of Individuals with regard to Automatic Processing of Personal Data, regarding supervisory authorities and transborder data flows|009874|BWBV0002948|en
182|2001-11-08|Second Additional Protocol to the European Convention on Mutual Assistance in Criminal Matters|009826|BWBV0003125|en
183|2001-11-08|European Convention for the Protection of the Audiovisual Heritage|||
184|2001-11-08|Protocol to the European Convention for the Protection of the Audiovisual Heritage, on the Protection of Television Productions|||
185|2001-11-23|Convention on Cybercrime|009852|BWBV0001839|en
186|2002-01-24|Additional Protocol to the Convention on Human Rights and Biomedicine concerning Transplantation of Organs and Tissues of Human Origin|009895|BWBV0005628|en
187|2002-05-03|Protocol No. 13 to the Convention for the Protection of Human Rights and Fundamental Freedoms, concerning the Abolition of the Death Penalty in all Circumstances|010333|BWBV0001788|en
188|2002-09-12|Additional Protocol to the Anti-Doping Convention|||
189|2003-01-28|Additional Protocol to the Convention on Cybercrime, concerning the Criminalisation of Acts of a Racist and Xenophobic Nature committed through Computer Systems|010573|BWBV0004845|en
190|2003-05-15|Protocol amending the European Convention on the Suppression of Terrorism|||
191|2003-05-15|Additional Protocol to the Criminal Law Convention on Corruption|010715|BWBV0001762|en
192|2003-05-15|Convention on Contact concerning Children|||
193|2003-11-06|European Convention for the Protection of Animals during International Transport (Revised)|010574|BWBV0003053|en
194|2004-05-13|Protocol No. 14 to the Convention for the Protection of Human Rights and Fundamental Freedoms, amending the Control System of the Convention|010903|BWBV0001786|en
195|2005-01-25|Additional Protocol to the Convention on Human Rights and Biomedicine, concerning Biomedical Research|||
196|2005-05-16|Council of Europe Convention on the Prevention of Terrorism|011297|BWBV0004604|en
197|2005-05-16|Convention on Action against Trafficking in Human Beings|011298|BWBV0004138|en
198|2005-05-16|Council of Europe Convention on Laundering, Search, Seizure and Confiscation of the Proceeds from Crime and on the Financing of Terrorism|011299|BWBV0003045|en
199|2005-10-27|Council of Europe Framework Convention on the Value of Cultural Heritage for Society|011340|BWBV0007033|en
200|2006-05-19|Council of Europe Convention on the Avoidance of Statelessness in Relation to State Succession|011382|BWBV0004054|en
201|2007-10-25|Council of Europe Convention on the Protection of Children against Sexual Exploitation and Sexual Abuse|011605|BWBV0004127|en
202|2008-11-27|European Convention on the Adoption of Children (Revised)|011675|BWBV0003426|en
203|2008-11-27|Additional Protocol to the Convention on Human Rights and Biomedicine concerning Genetic Testing for Health Purposes|||
204|2009-05-27|Protocol 14bis to the European Convention on Human Rights|||
205|2009-06-18|Council of Europe Convention on Access to Official Documents|||
206|2009-11-16|Protocol No. 3 to the European Outline Convention on Transfrontier Co-operation between Territorial Communities or Authorities concerning Euroregional Co-operation Groupings (ECGs)|012296|BWBV0004026|en
207|2009-11-16|Additional Protocol to the European Charter of Local Self-Government on the right to participate in the affairs of a local authority|012295|BWBV0003999|en
208|2010-05-27|Protocol Amending the Convention on Mutual Administrative Assistance in Tax Matters|||
209|2010-11-10|Third Additional Protocol to the European Convention on Extradition|012327|BWBV0005510|en
210|2011-05-11|Convention on preventing and combating violence against women and domestic violence|012294|BWBV0006074|en
211|2011-10-28|Council of Europe Convention on the Counterfeiting of Medical Products|||
212|2012-09-20|Fourth Additional Protocol to the European Convention on Extradition|012799|BWBV0007125|en
213|2013-06-24|Protocol 15 to the European Convention on Human Rights|||
214|2013-10-02|Protocol No. 16 to the Convention for the Protection of Human Rights and Fundamental Freedoms|012861|BWBV0006299|en
215|2014-09-18|Convention on the Manipulation of Sports Competitions|012908|BWBV0006419|en
216|2015-03-25|Council of Europe Convention against Trafficking in Human Organs|||
217|2015-10-22|Additional Protocol to the Council of Europe Convention on the Prevention of Terrorism|013172|BWBV0006641|en
218|2016-07-03|Council of Europe Convention on an Integrated Safety, Security and Service Approach at Football Matches and Other Sports Events|013339|BWBV0006615|en
219|2016-08-01|Protocol amending the European Landscape Convention|||
220|2017-01-30|Council of Europe Convention on Cinematographic Co-Production (revised)|013364|BWBV0006663|en
221|2017-05-19|Council of Europe Convention on Offences relating to Cultural Property|||
222|2017-11-22|Protocol amending the Additional Protocol to the Convention on the Transfer of Sentenced Persons|||
223|2018-10-10|Protocol amending the Convention for the Protection of Individuals with regard to Automatic Processing of Personal Data|012982|BWBV0006775|en
224|2022-05-12|Second Additional Protocol to the Convention on Cybercrime on enhanced co-operation and disclosure of electronic evidence|013833|BWBV0006966|en
225|2024-09-05|Council of Europe Framework Convention on Artificial Intelligence and Human Rights, Democracy and the Rule of Law|013947|BWBV0007089|en
226|2025-05-13|Council of Europe Convention for the Protection of the Profession of Lawyer|014133|BWBV0007100|en,fr
227|2025-09-19|Third Additional Protocol to the European Convention on Mutual Assistance in Criminal Matters|||
228|2025-12-03|Council of Europe Convention on the Protection of the Environment through Criminal Law|||
229|2025-12-16|Convention establishing an International Claims Commission for Ukraine|014152|BWBV0007126|en
230|2026-03-26|Council of Europe Convention on the Co-production of Audiovisual Works in the form of Series|014161|BWBV0007154|en
231|2026-05-26|Protocol amending the Council of Europe Convention on the Prevention of Terrorism|||
"""


@dataclass(frozen=True)
class Verdrag:
    cets: str
    datum: str
    titel: str
    verdragnummer: str | None
    bwbv: str | None
    talen: tuple[str, ...]

    @property
    def id(self) -> str:
        return f"cets/{self.cets}"


def _verdrag(regel: str) -> Verdrag:
    cets, datum, titel, nummer, bwbv, talen = regel.split("|")
    return Verdrag(cets, datum, titel, nummer or None, bwbv or None, tuple(t for t in talen.split(",") if t))


VERDRAGEN: dict[str, Verdrag] = {v.id: v for v in map(_verdrag, TABEL.strip().splitlines())}


def verdrag(wet_id: str) -> tuple[Verdrag, str]:
    """Het verdrag en de taal bij een wet_id."""
    basis, _, taal = wet_id.partition(".")
    v = VERDRAGEN.get(basis)
    if v is None or v.bwbv is None:
        raise ValueError(f"onbekend verdrag {wet_id!r} (zie TABEL in rve.py)")
    return v, taal or "en"


def bwbv_id(wet_id: str) -> str | None:
    v = VERDRAGEN.get(wet_id.partition(".")[0])
    return v.bwbv if v else None


# In het Sociaal Handvest tellen deel I (de beginselen) en deel II (de verplichtingen) allebei vanaf 1. "Article 6" is dat uit
# deel II; de andere artikelen met een dubbel nummer krijgen hun deel ervoor.
_KAAL = {"cets/035": "PART II ", "cets/163": "PART II "}
_DEEL = re.compile(r"(?:annexe?|appendix|addendum|protocol|part|section|title|chapter)(?: (?:[IVX]+|\d+(?:bis)?|[A-Z]))?\b", re.I)


def _naam(kop: str) -> str:
    """De korte naam van een onderdeel: `SECTION II Provisional …` → `Section II`."""
    m = _DEEL.match(kop)
    woord, _, nummer = (m[0] if m else shorten(kop, 30, placeholder="")).partition(" ")
    return f"{woord.capitalize() if woord.isupper() else woord} {nummer}".strip()


def _uniek(artikelen: list[Artikel], kaal: str = "") -> list[Artikel]:
    """Komt een nummer vaker voor (nieuwe telling per deel), dan komt de naam van het deel ervoor: `Section II 1`.

    `store` bewaart van een dubbel nummer alleen het eerste artikel."""
    aantal = Counter(a.nummer for a in artikelen)
    gezien: set[str] = set()
    for a in artikelen:
        pad = a.pad or ""
        if aantal[a.nummer] > 1 and pad and not (kaal and f"{pad} ".startswith(kaal)):
            a.nummer = f"{_naam(pad.split(' › ')[0])} {a.nummer}"
        basis, n = a.nummer, 2
        while a.nummer in gezien:
            a.nummer, n = f"{basis} ({n})", n + 1
        gezien.add(a.nummer)
    return artikelen


def _doorlopend(el: ET.Element) -> list[str]:
    """De tekst van een onderdeel zonder eigen artikelen, met tussenkoppen, in de volgorde van de bron."""
    regels = []
    for kind in el:
        if kind.tag == "kop":
            regels.append(" ".join(x for x in bwb._kop(el) if x))
        elif stuk := bwb._stuk(kind):
            regels.append(stuk)
        else:
            regels += _doorlopend(kind)
    return [r for r in regels if r]


def _met_losse_tekst(wettekst: ET.Element, naam: str = "") -> list[Artikel]:
    """De genummerde artikelen, plus de tekst die ernaast staat: de aanhef of tabel van een deel ("The Parties undertake …")
    onder de naam van dat deel, en een artikel zonder nummer onder `naam`."""
    uit = bwb._artikelen(wettekst)
    ongenummerd = []
    for el in wettekst.iter():
        kop = " ".join(x for x in bwb._kop(el) if x)
        if el.tag == "artikel":
            if not bwb._kop(el)[1]:
                ongenummerd += _doorlopend(el)
        elif tekst := "\n\n".join(r for d in el.findall("structuurtekst") for r in _doorlopend(d)):
            plek = next((i for i, a in enumerate(uit) if (a.pad or "").split(" › ")[-1] == kop), len(uit))
            uit.insert(plek, Artikel(nummer=_naam(kop) or naam, tekst=tekst, pad=kop or None))
    if ongenummerd:
        uit.append(Artikel(nummer=naam, tekst="\n\n".join(ongenummerd)))
    return uit


def _bijlagen(verdrag: ET.Element) -> list[Artikel]:
    """Alles na het eerste `<verdragtekst>`: protocollen en bijlagen.

    Heeft zo'n onderdeel genummerde artikelen, dan blijven dat artikelen, met de naam van het onderdeel ervoor
    (`Protocol 1`). Anders is het één tekst onder die naam (`Appendix II`). Een toelichtend rapport hoort niet bij het
    verdrag en valt weg."""
    uit: list[Artikel] = []
    for deel in verdrag.findall("verdragtekst")[1:]:
        kop = " ".join(x for x in bwb._kop(deel) if x)
        if re.match(r"rapport explicatif|explanatory report", kop, re.I):
            continue
        naam = _naam(kop) or "Annex"
        wettekst = deel.find("wettekst")
        genummerd = []
        if wettekst is not None and bwb._artikelen(wettekst):
            genummerd = _uniek(_met_losse_tekst(wettekst))
            for a in genummerd:
                a.nummer, a.pad = f"{naam} {a.nummer}".strip(), " › ".join(x for x in (kop, a.pad) if x)
        else:
            tekst = _doorlopend(deel)[bool(kop):]
            genummerd = [Artikel(nummer=naam, tekst="\n\n".join(tekst), opschrift=kop or None)] if tekst else []
        uit += genummerd
    return uit


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    v, taal = verdrag(wet_id)
    g = next((g for t, _soort, g in bwb.parse_verdrag(data, wet_id, bron_url) if t == taal and g.artikelen), None)
    if g is None:
        raise RuntimeError(f"{wet_id}: {v.bwbv} heeft geen tekst in taal {taal!r}")
    if g.verdragnummer != v.verdragnummer:
        raise RuntimeError(f"{wet_id}: {v.bwbv} hoort bij verdrag {g.verdragnummer}, niet bij {v.verdragnummer}")
    root = ET.fromstring(data)
    bwb._schoon(root)
    bron = next(x for x in root.iter("verdrag") if x.get(bwb._XML_LANG) == taal)
    hoofd = _met_losse_tekst(bron.find(".//wettekst"), "Text")
    g.artikelen = _uniek(_uniek(hoofd, _KAAL.get(v.id, "")) + _bijlagen(bron))
    g.titel = titel or v.titel
    return g


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    v, _taal = verdrag(wet_id)
    with client(timeout=120.0) as c:
        regeling = bwb.geldende_toestand(v.bwbv, c)
        r = c.get(regeling.url)
        r.raise_for_status()
    return parse(r.content, wet_id, regeling.url, titel)
