THE WARS OF THE 20TH CENTURY — 0.1.14

INSTALLATION (WINDOWS)
1. Close Crusader Kings III and the Paradox launcher.
2. Extract the entire ZIP into the CK3 user-data folder:
   %USERPROFILE%\Documents\Paradox Interactive\Crusader Kings III\
   Extract into this folder, not into its mod subfolder. The ZIP already contains mod\. If Documents is redirected to OneDrive or you use a custom CK3 user-data folder, use that actual folder instead.
3. Confirm these paths exist:
   mod\20th_Century_Wars_0.1.14.mod
   mod\20th_Century_Wars_0.1.14\descriptor.mod
4. In the launcher, enable “The Wars of the 20th Century 0.1.14” in your playset and launch CK3.
5. Choose the 1 January 1901 or 1 January 1929 start. No End Date remains the default.

WHY THERE ARE TWO DESCRIPTORS
- mod\20th_Century_Wars_0.1.14.mod is the launcher descriptor. Its path= line points to the content folder.
- mod\20th_Century_Wars_0.1.14\descriptor.mod stays inside the mod folder and has no path= line.
- Keep both. Their name, version, supported_version, and replace_path entries match.

WHAT THIS VERSION ADDS
- Adds Habsburg and Romanov family branches, date-specific marriage links, separate Hohenberg and Burg house identities, and the Marie Alexandrovna parent correction.
- Displays the British royal house as Saxe-Coburg-Gotha in 1901 and Windsor in 1929; the future-renaming explanation is documentation only, not part of a visible house name.
- Carries forward the 0.1.12 direct e_britannia liege assignments for the 432 descendant titles on 1901-01-01. The user reported that CK3 still displayed the British rulers as unorganized/independent, so that behavior remains unresolved and deferred for a later runtime-focused pass. This family release changes no further British lieges.
- Keeps the Faroes under Denmark and records Orkney/Shetland de jure under Scotland; in the 1901 test their actual liege is directly e_britannia like every other British Isles title. The separate 1929 Irish Free State personal-union title remains unchanged.
- Gives all map-placeholder rulers explicit regional CK3 cultures and culture-based Faith proxies; the British Isles use the generic Christian proxy with a plain English display label.
- Repairs 42 geographic county/duchy records that pointed to vacant immediate liege titles and records independent, disputed, religious, merchant, and family-title exceptions in MapChanges.txt. The Philippine kingdoms remain the one documented state-title exception because vanilla has no U.S. title.
- Covers all 130 selectable bookmark slots (128 distinct people), with documentation for the formal title-holder selector corrections.
- Adds historically named dynastic houses and 115 British royal relatives, then adds 103 Habsburg and Romanov relatives in 0.1.14. The current build has 291 additional family/support records beyond the 398 documented roster/selectable people. Documented parent and spouse links are implemented where supported.
- Audits exact-date title holders, records dynastic and office succession separately, and leaves nonexistent crowns and CK3 umbrella empires vacant.
- Adds Documentation\TitleSuccession.txt with exact-date sovereigns, office succession, family links, and the distinction between historical polity names and CK3 map handles.
- Keeps two date groups: 1901.1.1 and 1929.1.1.
- Synchronizes 400 core dated roster profiles to 387 unique roster characters, with 11 supplemental selectable profiles and 291 additional family/support records (689 total named/custom histories). Thirteen people present in both core rosters share one character ID, preventing duplicate copies in either start.
- Gives each unique character one custom dynasty, house, and Roads to Power noble-family title. Shared characters use one identity and one title with separate 1901 and 1929 history entries.
- Makes 51 1901 profiles and 79 1929 profiles selectable as heads of state or serving heads of government, grouped into 11 and 18 bookmark scenarios. The other 270 profiles are in the world but are not bookmark starts. Existing save-derived placeholder holders remain on map titles not reassigned in this milestone.
- Adds explicit gender and CK3 character ID to every roster profile; recalculates age from each exact start date; and keeps the profile data synchronized with mod history. Four minors have no unsupported adult personality traits, and random trait generation is disabled for these historical records. No DNA or cosmetic data was changed. Modifier fields remain none.
- Uses only country title IDs found in the supplied vanilla/DLC landed-title archive, plus the new c_nf_w20c_ family titles. No Renovatio title IDs, files, or dependencies are included.

DLC AND LIMITS
- Roads to Power is required for the custom noble-family titles and bookmark layer. The user reports owning it.
- East and Southeast Asian title/culture IDs appear in the supplied game-file sources, but All Under Heaven was not on the reported DLC list. Compatibility without that expansion still needs an in-game check.
- CK3's supplied map has no exact counties for South Africa, Tonga, Australia, or New Zealand. Their family titles use nearest map-edge county proxies until the map milestone.
- This release does not add historically accurate borders, modern governments, prime-ministerial offices, programmed wars, or events. The 1280 save-derived political title scaffold remains rough and is shared by both dates. The newly created family titles do not alter barony map geometry.
- The bookmark backgrounds remain provisional 1920×1080 DXT5 art, not historical political maps or per-ruler border highlights.

DOCUMENTATION
The Documentation\ folder contains WarMaster.txt, Changelog.txt, Characters01.txt, Characters29.txt, Nations01.txt, Nations29.txt, TitleSuccession.txt, Events.txt, Conflicts.txt, TraitsAndModifiers.txt, CharacterAudit.txt, ConsolidationManifest.txt, BritishRoyalFamily.txt, and HabsburgRomanovFamilies.txt. These files hold the project plan and research/reference material; gameplay character history and family titles are implemented separately under mod\.

CHARACTER AUDIT
The new Documentation\CharacterAudit.txt inventories every implemented character history record, current culture key, life dates, and immediate-family links currently coded. It includes sourced immediate-family notes for 79 previously unlinked leaders; three parent links were encoded where both people already had records, leaving 76 without direct links. It also records culture corrections and documented CK3 proxies. The attached culture-history archive is not the culture-definition folder. See WarMaster.txt for the next research steps on family completion, culture validation, trench warfare, parliamentary systems, naval combat, and mobilization.

0.1.9 LOAD CONSOLIDATION
The runtime history folders now contain one ordered script file each for character, province, and title history. The ConsolidationManifest.txt records exact block-sequence checks. All history data and all 29 bookmark-ID DDS files remain present. History files were reduced from 475 to 3 and package entries from 527 to 56; the ZIP is about 0.9% smaller because the bookmark artwork files must retain separate ID paths. This reduces file and directory overhead but does not reduce the underlying game data or its memory use.

TEST STATUS
Static consistency checks cover the 400 core roster entries, 387 unique core roster characters, 11 supplemental selectable profiles, 291 additional family/support records, house labels, birth/death dates, explicit gender, trait IDs, family-title holders, bookmark links, the 432 direct 1901 British title liege assignments and preserved title history (although the user reports that displayed vassalage remains wrong), unchanged 1929 title history, all edited geographic title/holder references, all 9,440 placeholder faith/culture assignments, descriptor versions, and absence of third-party title references. CK3 was not available to launch in the build workspace, so launcher, DLC compatibility, bookmark UI, displayed vassalage (reported by the user as unresolved), vassal-limit effects, and other in-game behavior are not confirmed.

BRITISH ROYAL FAMILY PASS
The archive includes the implemented family lineage in history/characters and a readable overview at Documentation/BritishRoyalFamily.txt, including the Victoria Eugenie branch, Prince Philip's sisters, and additional descendants. Family members are in-world; bookmark-selectable leaders are unchanged. London remains the e_britannia capital through c_middlesex and b_london, which are held by Victoria and George V respectively at the two starts.
