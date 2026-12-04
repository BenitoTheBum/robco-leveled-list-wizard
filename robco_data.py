"""Static registries, Pool Matrix definitions, faction ratios, and addon loaders."""

import json
import os
from typing import Dict, List, Tuple

WEAPON_LISTS: List[Tuple[str, str]] = [
    # Raiders & Forged
    ("Raiders -> 1. Grunts & Scavengers (LLI_Raider_Weapons)", "Fallout4.esm|0x0005E8E5"),
    ("Raiders -> 2. Rifles (LLI_Raider_Weapons_Rifle)", "Fallout4.esm|0x0023D8C9"),
    ("Raiders -> 3. Veterans & Auto (LLI_Raider_Auto)", "Fallout4.esm|0x0023D8CA"),
    ("Raiders -> 4. Bosses & Heavies (LLI_Raider_Weapons_Boss)", "Fallout4.esm|0x0005F42F"),
    ("Raiders -> 5. Melee Weapons (LLI_Raider_Melee)", "Fallout4.esm|0x000EB30E"),
    ("Forged -> 1. Forged Weapons (LLI_Forged_Weapons)", "Fallout4.esm|0x0013A3B8"),
    # Gunners
    ("Gunners -> 1. Troopers Semi-Auto (LLI_Gunner_SemiAuto)", "Fallout4.esm|0x000FD39E"),
    ("Gunners -> 2. Assault Auto (LLI_Gunner_Auto)", "Fallout4.esm|0x000FD39F"),
    ("Gunners -> 3. Marksmen & Snipers (LLI_Gunner_Sniper)", "Fallout4.esm|0x00232869"),
    ("Gunners -> 4. Heavy Weapons (LLI_Gunner_Heavy)", "Fallout4.esm|0x000FD3A0"),
    ("Gunners -> 5. Commanders & Bosses (LLI_Gunner_SemiAuto_Boss)", "Fallout4.esm|0x00247551"),
    # Brotherhood of Steel
    ("Brotherhood -> 1. Scribes & Pilots Sidearms (LLI_BoSScribe_Weapons)", "Fallout4.esm|0x00076A1F"),
    ("Brotherhood -> 2. Foot Soldiers All Weapons (LLI_BoSSoldier_Weapons)", "Fallout4.esm|0x00076A1A"),
    ("Brotherhood -> 3. Foot Soldiers Semi-Auto (LLI_BoSSoldier_SemiAuto)", "Fallout4.esm|0x00160154"),
    ("Brotherhood -> 4. Foot Soldiers Auto (LLI_BoSSoldier_Auto)", "Fallout4.esm|0x00160155"),
    ("Brotherhood -> 5. Power Armor Gatling & Miniguns (LLI_BoSSoldier_MinigunOrGatling)", "Fallout4.esm|0x00160157"),
    ("Brotherhood -> 6. Power Armor Missile Launchers (LLI_BoSSoldier_MissileLauncher)", "Fallout4.esm|0x00160156"),
    # Minutemen
    ("Minutemen -> 1. Militia Semi-Auto (LL_Minutemen_Weapons_NonAuto)", "Fallout4.esm|0x001BF0B8"),
    ("Minutemen -> 2. Patrols Auto (LL_Minutemen_Weapons_Auto)", "Fallout4.esm|0x001BF0B9"),
    # Railroad
    ("Railroad -> 1. Agent Weapons (LLI_RRAgent_Weapons)", "Fallout4.esm|0x00183303"),
    ("Railroad -> 2. Railway Rifles (LL_RailwayRifle)", "Fallout4.esm|0x00188A7A"),
    # Institute
    ("Institute -> 1. Synth General Weapons (LLI_Synth_Weapons)", "Fallout4.esm|0x0011B474"),
    ("Institute -> 2. Institute Laser Guns (LL_InstituteLaserGun)", "Fallout4.esm|0x001A7777"),
    ("Institute -> 3. Coursers & Bosses (LL_InstituteLaserGun_Boss)", "Fallout4.esm|0x001A777B"),
    ("Institute -> 4. Heavy Synth Missile Launchers (LLI_Synth_Inst_MissileLauncher)", "Fallout4.esm|0x00176196"),
    # Triggermen
    ("Triggermen -> 1. Submachine Guns & Rifles (LLI_Triggerman_Weapons_Rifle_Auto)", "Fallout4.esm|0x00188B20"),
    ("Triggermen -> 2. Pistols & Sidearms (LLI_Triggerman_Weapons_Pistol)", "Fallout4.esm|0x0017412E"),
    # Super Mutants
    ("Super Mutants -> 1. Automatic Rifles (LLI_Supermutant_Autorifle)", "Fallout4.esm|0x000EDCCD"),
    ("Super Mutants -> 2. Semi-Auto Rifles (LLI_Supermutant_Semiauto_Rifle)", "Fallout4.esm|0x00146153"),
    ("Super Mutants -> 3. Miniguns & Heavy (LLI_Supermutant_Minigun)", "Fallout4.esm|0x00109248"),
    ("Super Mutants -> 4. Missile Launchers (LLI_Supermutant_Missile)", "Fallout4.esm|0x0010C40D"),
    # General, Settlers, Vendors & Loot
    ("Wastelanders -> 1. Settler & Caravan Weapons (LL_Weapons_Settler)", "Fallout4.esm|0x00067391"),
    ("Wastelanders -> 2. Generic Shotguns (LL_Shotgun)", "Fallout4.esm|0x00022646"),
    ("Wastelanders -> 3. Generic Submachine Guns (LL_SubmachineGun)", "Fallout4.esm|0x0015B044"),
    ("Vendors -> 1. General Weapon Stores (LL_Vendor_Weapon_GunGeneralStore)", "Fallout4.esm|0x002049DD"),
    ("Vendors -> 2. Specialty Gun Shops (LL_Vendor_Weapon_GunSpecialty)", "Fallout4.esm|0x0008531F"),
    ("Vendors -> 3. Brotherhood Quartermaster (LL_Vendor_Weapon_GunBoS)", "Fallout4.esm|0x002049DB"),
    ("Vendors -> 4. Melee & Blades (LL_Vendor_Weapon_Melee)", "Fallout4.esm|0x00153515"),
    ("Dungeon Loot -> Boss Trunks & Weapon Drops (LL_Weapon_Any_Boss)", "Fallout4.esm|0x000673AF"),
    ("Legendaries -> Legendary Weapon Pool (LGND_PossibleLegendaryItemBaseLists_Weapons)", "Fallout4.esm|0x001CCDA9"),
    # DLC Conditional Lists
    ("Automatron -> Rust Devil Weapons (DLC01_LLI_RustDevil_Weapons)", "DLCRobot.esm|0x00008B8C"),
    ("Far Harbor -> Trapper Weapons (DLC03_LLI_Trapper_Weapons)", "DLCCoast.esm|0x000207E8"),
    ("Far Harbor -> Children of Atom Weapons (DLC03_LLI_CoA_Weapons)", "DLCCoast.esm|0x0004332C"),
    ("Nuka-World -> Operators Weapons (DLC04_LLI_Raider_Operators_Weapons)", "DLCNukaWorld.esm|0x00023E59"),
    ("Nuka-World -> Disciples Weapons (DLC04_LLI_Raider_Disciples_Weapons)", "DLCNukaWorld.esm|0x00023E5A"),
    ("Nuka-World -> Pack Weapons (DLC04_LLI_Raider_Pack_Weapons)", "DLCNukaWorld.esm|0x00023E5B"),
]

ARMOR_LISTS: List[Tuple[str, str]] = [
    # Raiders & Forged
    ("Raiders -> 1. Grunts & Scavengers (LLI_Armor_Raider_Mixed)", "Fallout4.esm|0x0019C0D8"),
    ("Raiders -> 2. Veterans & Bosses (LLI_Armor_Raider_Boss_Outfit)", "Fallout4.esm|0x000DF24A"),
    ("Raiders -> 3. Raider Power Armor (LLI_Armor_Power_Raider)", "Fallout4.esm|0x00153393"),
    ("Forged -> 1. Forged Armor (LLI_Armor_Forged)", "Fallout4.esm|0x0013A3B7"),
    # Gunners
    ("Gunners -> 1. Conscripts & Troopers (LLI_Armor_Gunner_Outfit)", "Fallout4.esm|0x000FD39C"),
    ("Gunners -> 2. Underarmors & Fatigues (LLI_Underarmor_Gunner)", "Fallout4.esm|0x0022522A"),
    ("Gunners -> 3. Officers & Bosses (LLI_Armor_Gunner_Boss)", "Fallout4.esm|0x00247556"),
    ("Gunners -> 4. Gunner Power Armor (LLI_Armor_Power_Gunner_Outfit)", "Fallout4.esm|0x0022B61A"),
    # Brotherhood of Steel
    ("Brotherhood -> 1. Scribes Robes & Field Gear (LL_Armor_BoSScribe_Random)", "Fallout4.esm|0x0016BAD3"),
    ("Brotherhood -> 2. Pilots & Lancers Flight Gear (LLI_Armor_BoSPilot_Outfit)", "Fallout4.esm|0x0012BC99"),
    ("Brotherhood -> 3. Foot Soldiers Combat Armor (LLI_Armor_BoSCombatArmor_Outfit)", "Fallout4.esm|0x00076A28"),
    ("Brotherhood -> 4. Foot Soldiers Uniforms & Armor (LLI_BoSSoldierOutfit)", "Fallout4.esm|0x00223335"),
    ("Brotherhood -> 5. Power Armor Units (LL_Armor_Power_Set)", "Fallout4.esm|0x0018AE53"),
    # Minutemen
    ("Minutemen -> 1. Militia Outfits (LL_Minutemen_Outfit)", "Fallout4.esm|0x000B23D2"),
    ("Minutemen -> 2. Armored Gear (LL_Minutemen_Armored)", "Fallout4.esm|0x001BF0CC"),
    ("Minutemen -> 3. General Patrols Clothes or Armor (LL_Minutemen_Clothes_or_Armor)", "Fallout4.esm|0x001BF0CD"),
    # Railroad
    ("Railroad -> 1. Agent Armored Coats (LL_Armor_Railroad)", "Fallout4.esm|0x001ABC6B"),
    ("Railroad -> 2. Undercover Clothing & Disguises (LL_Railroad_ClothingArmor)", "Fallout4.esm|0x0020DE46"),
    # Institute
    ("Institute -> 1. Clean Synth Armor Sets (LL_Armor_Synth_Set_Full)", "Fallout4.esm|0x0022E2FB"),
    ("Institute -> 2. Surface / Dirty Synth Armor (LL_Armor_Synth_Set_Full_Dirty)", "Fallout4.esm|0x000481D3"),
    ("Institute -> 3. Lab Coats & Uniforms (LL_Clothes_Institute)", "Fallout4.esm|0x001A6B10"),
    # Children of Atom & Triggermen
    ("Children of Atom -> 1. Cultist Robes & Gear (LLI_ChildrenOfAtom_Clothes)", "Fallout4.esm|0x0022CDF1"),
    ("Triggermen -> 1. Mobster Suits & Fedoras (LL_Armor_Triggerman)", "Fallout4.esm|0x000EBE8E"),
    # Diamond City & Wastelanders
    ("Diamond City -> Security Gear (LLI_DiamondCitySecurityEquipment)", "Fallout4.esm|0x0002332F"),
    ("Wastelanders -> 1. General Wasteland Armor (LL_Armor_Any)", "Fallout4.esm|0x0009AC3F"),
    ("Wastelanders -> 2. Settler & Citizen Outfits (LL_Clothes_Any)", "Fallout4.esm|0x00067390"),
    # Power Armor & Super Mutants
    ("Power Armor -> 1. World & Boss Frames (LL_Armor_Power_Set)", "Fallout4.esm|0x0018AE53"),
    ("Power Armor -> 2. Power Armor Vendors (VL_Vendor_PowerArmor)", "Fallout4.esm|0x00137824"),
    ("Super Mutants -> 1. Armor & Gear (LL_SupermutantArmor)", "Fallout4.esm|0x000F757F"),
    # Vendors, Loot & Legendaries
    ("Vendors -> 1. General Armor & Clothing Stores (VL_Vendor_Armor)", "Fallout4.esm|0x00075966"),
    ("Vendors -> 2. Armor Merchants (LL_Vendor_Armor)", "Fallout4.esm|0x00240100"),
    ("Dungeon Loot -> Boss Trunks & Armor Drops (LLC_Trunk_Boss)", "Fallout4.esm|0x000673AE"),
    ("Legendaries -> Legendary Armor Pool (LGND_PossibleLegendaryItemBaseLists_Armor)", "Fallout4.esm|0x001CCDAA"),
    # DLC Conditional Lists
    ("Automatron -> Rust Devil Armor (DLC01_LLI_Armor_RustDevil_Outfit)", "DLCRobot.esm|0x00008B8E"),
    ("Far Harbor -> Trapper Armor (DLC03_LLI_Armor_Trapper_Outfit)", "DLCCoast.esm|0x000207EA"),
    ("Far Harbor -> Coastal Armor (DLC03_Armor_Coastal)", "DLCCoast.esm|0x00048859"),
    ("Nuka-World -> Operators Armor (DLC04_LLI_Armor_Operators_Outfit)", "DLCNukaWorld.esm|0x00023E5C"),
    ("Nuka-World -> Disciples Armor (DLC04_LLI_Armor_Disciples_Outfit)", "DLCNukaWorld.esm|0x00023E5D"),
    ("Nuka-World -> Pack Armor (DLC04_LLI_Armor_Pack_Outfit)", "DLCNukaWorld.esm|0x00023E5E"),
]

CREATURE_LISTS: List[Tuple[str, str]] = [
    ("Raiders -> 1. Scavenger & Grunt Spawns (LCharRaider)", "Fallout4.esm|0x00022E48"),
    ("Raiders -> 2. Veteran & Boss Spawns (LCharRaiderBoss)", "Fallout4.esm|0x0007CE08"),
    ("Raiders -> 3. Attack Dog Spawns (LCharRaiderDog)", "Fallout4.esm|0x001CF295"),
    ("Gunners -> 1. Trooper Spawns (LCharGunner)", "Fallout4.esm|0x000FD39A"),
    ("Gunners -> 2. Commander & Boss Spawns (LCharGunnerBoss)", "Fallout4.esm|0x000FD3A9"),
    ("Gunners -> 3. Gunner Assaultrons (LCharAssaultronGunner)", "Fallout4.esm|0x0022CDFA"),
    ("Gunners -> 4. Gunner Sentry Bots (LCharSentryBotGunner)", "Fallout4.esm|0x0022CDFC"),
    ("Brotherhood -> 1. Foot Soldier Spawns (LCharBoSSoldier)", "Fallout4.esm|0x00076A03"),
    ("Brotherhood -> 2. Scribe Spawns (LCharBoSScribe)", "Fallout4.esm|0x00076A04"),
    ("Brotherhood -> 3. Pilot / Lancer Spawns (LCharBoSPilot)", "Fallout4.esm|0x0012BC91"),
    ("Brotherhood -> 4. Power Armor Knight/Paladin Spawns (LCharBoSSoldierPowerArmor)", "Fallout4.esm|0x0020D3E1"),
    ("Institute -> 1. Synth Troopers (LCharSynth)", "Fallout4.esm|0x000E6B42"),
    ("Institute -> 2. Synth Bosses & Heavies (LCharSynthBoss)", "Fallout4.esm|0x001FDE6D"),
    ("Institute -> 3. Coursers (LCharSynthCourser)", "Fallout4.esm|0x001628EF"),
    ("Institute -> 4. Scientists & Doctors (LCharInstituteScientist)", "Fallout4.esm|0x00167FB4"),
    ("Minutemen -> 1. Militia Spawns (LCharMinutemen)", "Fallout4.esm|0x001BF0C2"),
    ("Railroad -> 1. Agent Spawns (LCharRRAgent)", "Fallout4.esm|0x0018330D"),
    ("Children of Atom -> 1. Cultist Spawns (LCharChildrenofAtom)", "Fallout4.esm|0x0002FB87"),
    ("Triggermen -> 1. Mobster Spawns (LCharTriggerman)", "Fallout4.esm|0x00083AD5"),
    ("Triggermen -> 2. Boss Spawns (LCharTriggermanBoss)", "Fallout4.esm|0x00249694"),
    ("Super Mutants -> 1. Ranged & Assault (LCharSuperMutantAllRanged)", "Fallout4.esm|0x001478BC"),
    ("Super Mutants -> 2. Melee & Suiciders (LCharSuperMutantMelee)", "Fallout4.esm|0x000EDCDE"),
    ("Super Mutants -> 3. Boss & Primus Spawns (LCharSuperMutantAllRangedBoss)", "Fallout4.esm|0x001FDE6C"),
    ("Super Mutants -> 4. Behemoths (LCharSMBehemoth)", "Fallout4.esm|0x0012B97D"),
    ("Ghouls -> 1. Feral Ghouls (LCharFeralGhoul)", "Fallout4.esm|0x000758AE"),
    ("Ghouls -> 2. Glowing Ones (LCharFeralGhoulGlowingOne)", "Fallout4.esm|0x000D39EE"),
    ("Ghouls -> 3. Ghoul Reavers & Bosses (LCharFeralGhoulBoss)", "Fallout4.esm|0x001FDE64"),
    ("Robots -> 1. Sentry Bots (LCharSentryBot)", "Fallout4.esm|0x0012BC12"),
    ("Robots -> 2. Assaultrons (LCharAssaultron)", "Fallout4.esm|0x00121D51"),
    ("Robots -> 3. Protectrons (LCharProtectron)", "Fallout4.esm|0x00106B08"),
    ("Robots -> 4. Mr. Gutsy (LCharMrGutsy)", "Fallout4.esm|0x00146CE3"),
    ("Robots -> 5. Mr. Handy (LCharMrHandy_Random)", "Fallout4.esm|0x0014F6E3"),
    ("Mammals -> 1. Yao Guai (LCharYaoGuai)", "Fallout4.esm|0x000B3D7F"),
    ("Mammals -> 2. Molerats (LCharMolerat)", "Fallout4.esm|0x000342C8"),
    ("Mammals -> 3. Radstags (LCharRadStag)", "Fallout4.esm|0x00090E56"),
    ("Mammals -> 4. Wild & Mongrel Dogs (LCharViciousDog)", "Fallout4.esm|0x0007313E"),
    ("Mammals -> 5. Super Mutant Hounds (LCharMutantHound)", "Fallout4.esm|0x0011E4BF"),
    ("Bugs -> 1. Radscorpions (LCharRadScorpion)", "Fallout4.esm|0x00020B87"),
    ("Bugs -> 2. Bloatflies (LCharBloatfly)", "Fallout4.esm|0x00033208"),
    ("Bugs -> 3. Bloodbugs (LCharBloodbug)", "Fallout4.esm|0x0002866D"),
    ("Bugs -> 4. Stingwings (LCharStingwing)", "Fallout4.esm|0x0007BB0C"),
    ("Bugs -> 5. Radroaches (LCharRadroach)", "Fallout4.esm|0x0016CA45"),
    ("Reptiles & Mirelurks -> 1. Deathclaws (LCharDeathclaw)", "Fallout4.esm|0x0007533D"),
    ("Reptiles & Mirelurks -> 2. Mirelurks All (LCharMirelurkAll)", "Fallout4.esm|0x0019DDD8"),
    ("Reptiles & Mirelurks -> 3. Mirelurk Hunters (LCharMirelurkHunter)", "Fallout4.esm|0x000AEC42"),
    ("Reptiles & Mirelurks -> 4. Mirelurk Kings (LCharMirelurkKing)", "Fallout4.esm|0x000FABCC"),
    ("Reptiles & Mirelurks -> 5. Mirelurk Queens (LCharMirelurkQueen)", "Fallout4.esm|0x001184E0"),
]

WEAPON_ARCHETYPES = ("Pistol", "SMG", "Shotgun", "Rifle", "AutoRifle", "Sniper", "Heavy", "Melee")
FACTIONS_WITH_POOLS = (
    "Gen", "Raider", "Gunner", "BoS", "Minutemen", "Railroad",
    "Institute", "SuperMutant", "Triggerman", "ChildrenOfAtom",
    "Forged", "Enclave", "RustDevil", "Trapper", "Operators", "Disciples", "Pack", "AtomCats",
)

DEFAULT_FACTION_RATIOS: Dict[str, Tuple[int, int]] = {
    "Raider": (3, 1),
    "BoS": (3, 1),
    "Institute": (4, 0),
    "Gunner": (1, 2),
    "Minutemen": (1, 3),
    "Railroad": (2, 2),
    "SuperMutant": (3, 1),
    "Triggerman": (3, 1),
    "ChildrenOfAtom": (4, 0),
}

POOL_DESCRIPTIONS: Dict[str, str] = {
    "POOL::Gen_Ball_Pistol": "Neutral Ballistic Pistols -> Raiders, Gunners, Minutemen, Railroad, Triggermen, Settlers, Vendors",
    "POOL::Gen_Ball_SMG": "Neutral Ballistic SMGs -> Raiders, Gunners, Minutemen, Railroad, Triggermen, Vendors",
    "POOL::Gen_Ball_Shotgun": "Neutral Shotguns -> Raiders, Gunners, Minutemen, Settlers, Caravan Guards, Vendors",
    "POOL::Gen_Ball_Rifle": "Neutral Semi-Auto Rifles -> Raiders, Gunners, Minutemen, Railroad, Triggermen, Settlers, Vendors",
    "POOL::Gen_Ball_AutoRifle": "Neutral Auto Rifles -> Raiders, Gunners, BoS Soldiers, Minutemen Patrols, Vendors",
    "POOL::Gen_Ball_Sniper": "Neutral Sniper Rifles -> Gunner Marksmen, Raider Veterans, Specialty Vendors",
    "POOL::Gen_Ball_Heavy": "Neutral Heavy Ballistic -> Raider Bosses, Gunner Heavies, Super Mutants, Boss Trunks",
    "POOL::Gen_Ball_Melee": "Neutral Melee Weapons -> Raiders, Super Mutants, Melee Vendors",
    "POOL::Gen_Ener_Pistol": "Neutral Energy Pistols -> Gunners, BoS Scribes, Railroad, Specialty Vendors (never Raiders)",
    "POOL::Gen_Ener_SMG": "Neutral Energy SMGs -> Gunners, BoS, Specialty Vendors",
    "POOL::Gen_Ener_Shotgun": "Neutral Energy Shotguns -> Gunners, BoS, Specialty Vendors",
    "POOL::Gen_Ener_Rifle": "Neutral Semi-Auto Energy Rifles -> Gunners, BoS, Railroad, Specialty Vendors",
    "POOL::Gen_Ener_AutoRifle": "Neutral Auto Energy Rifles -> Gunners, BoS Soldiers, Specialty Vendors",
    "POOL::Gen_Ener_Sniper": "Neutral Energy Snipers -> Gunner Marksmen, BoS, Specialty Vendors",
    "POOL::Gen_Ener_Heavy": "Neutral Heavy Energy -> BoS PA Units, Gunner Heavies, Boss Trunks",
    "POOL::Forged_Fire": "Flamers, Incinerators & Fire Weapons -> Forged & Raider Bosses",
    "POOL::Raider_Ball_Pistol": "Raider Ballistic Pistols -> CW Raiders, Rust Devils, Trappers, NW Gangs",
    "POOL::Raider_Ball_SMG": "Raider Ballistic SMGs -> CW Raiders, Rust Devils, Trappers, NW Gangs",
    "POOL::Raider_Ball_Shotgun": "Raider Shotguns -> CW Raiders, Rust Devils, Trappers, NW Gangs",
    "POOL::Raider_Ball_Rifle": "Raider Semi-Auto Rifles -> CW Raiders, Rust Devils, Trappers, NW Gangs",
    "POOL::Raider_Ball_AutoRifle": "Raider Auto Rifles -> Raider Veterans, Rust Devils, NW Gangs",
    "POOL::Raider_Ball_Sniper": "Raider Snipers -> Raider Veterans & Operators",
    "POOL::Raider_Ball_Heavy": "Raider Heavy Weapons -> Raider Bosses & Forged",
    "POOL::Raider_Ball_Melee": "Raider Melee -> Raider Melee & Forged",
    "POOL::Raider_Ener_Pistol": "Scrappy/Raider Energy Pistols -> CW Raiders & DLC Raiders",
    "POOL::Raider_Ener_Rifle": "Scrappy/Raider Energy Rifles -> CW Raiders & DLC Raiders",
    "POOL::BoS_Ball_Pistol": "BoS Ballistic Sidearms -> BoS Scribes & Pilots",
    "POOL::BoS_Ball_Rifle": "BoS Ballistic Rifles -> BoS Foot Soldiers",
    "POOL::BoS_Ball_AutoRifle": "BoS Ballistic Auto Rifles -> BoS Foot Soldiers",
    "POOL::BoS_Ball_Heavy": "BoS Heavy Ballistic -> BoS Power Armor Units",
    "POOL::BoS_Ener_Pistol": "BoS Energy Sidearms -> BoS Scribes & Pilots",
    "POOL::BoS_Ener_Rifle": "BoS Semi-Auto Energy -> BoS Foot Soldiers",
    "POOL::BoS_Ener_AutoRifle": "BoS Auto Energy -> BoS Foot Soldiers",
    "POOL::BoS_Ener_Heavy": "BoS Heavy Energy (Gatling Lasers) -> BoS Power Armor Units",
    "POOL::Gunner_Ball_Pistol": "Gunner Pistols -> Gunner Troopers",
    "POOL::Gunner_Ball_SMG": "Gunner SMGs -> Gunner Troopers",
    "POOL::Gunner_Ball_Shotgun": "Gunner Shotguns -> Gunner Troopers",
    "POOL::Gunner_Ball_Rifle": "Gunner Semi-Auto Rifles -> Gunner Troopers",
    "POOL::Gunner_Ball_AutoRifle": "Gunner Auto Rifles -> Gunner Assault",
    "POOL::Gunner_Ball_Sniper": "Gunner Snipers -> Gunner Marksmen",
    "POOL::Gunner_Ball_Heavy": "Gunner Heavy Weapons -> Gunner Heavies & Commanders",
    "POOL::Gunner_Ener_Rifle": "Gunner Energy Rifles -> Gunner Troopers & Commanders",
    "POOL::Gunner_Ener_AutoRifle": "Gunner Auto Energy -> Gunner Assault & Commanders",
    "POOL::Institute_Ener_Pistol": "Institute Energy Pistols -> Synths & Coursers",
    "POOL::Institute_Ener_Rifle": "Institute Energy Rifles -> Synths",
    "POOL::Institute_Ener_AutoRifle": "Institute Auto Energy -> Synths & Coursers",
    "POOL::Institute_Ener_Heavy": "Institute Heavy Weapons -> Heavy Synths",
    "POOL::Minutemen_Ball_Rifle": "Minutemen Rifles & Muskets -> Minutemen Militia",
    "POOL::Minutemen_Ball_AutoRifle": "Minutemen Auto Rifles -> Minutemen Patrols",
    "POOL::Railroad_Ball_Pistol": "Railroad Covert Pistols -> Railroad Agents",
    "POOL::Railroad_Ball_SMG": "Railroad SMGs -> Railroad Agents",
    "POOL::Railroad_Ball_Rifle": "Railroad Rifles -> Railroad Agents",
    "POOL::Railroad_Ener_Pistol": "Railroad Energy Pistols -> Railroad Agents",
    "POOL::Railroad_Ener_Rifle": "Railroad Energy Rifles -> Railroad Agents",
    "POOL::SuperMutant_Ball_Rifle": "Super Mutant Rifles -> Super Mutant Ranged",
    "POOL::SuperMutant_Ball_AutoRifle": "Super Mutant Auto Rifles -> Super Mutant Assault",
    "POOL::SuperMutant_Ball_Heavy": "Super Mutant Heavy Weapons -> Super Mutant Minigun/Missile",
    "POOL::SuperMutant_Ball_Melee": "Super Mutant 2H Melee -> Super Mutant Melee",
    "POOL::Triggerman_Ball_Pistol": "Triggerman Pistols -> Triggermen",
    "POOL::Triggerman_Ball_SMG": "Triggerman SMGs -> Triggermen",
    "POOL::Gen_ARMO_Civilian": "Civilian Clothes & Hats -> Settlers, Citizens, Railroad Undercover, Vendors",
    "POOL::Gen_ARMO_Wasteland": "Rugged Wasteland & Leather/Metal -> Raiders, Minutemen, Railroad, Caravan Guards, Vendors",
    "POOL::Gen_ARMO_Tactical": "High-DR Tactical & Combat Rigs -> Gunners, BoS Scouts, Specialty Vendors (never Railroad/Triggermen)",
    "POOL::Gen_ARMO_PowerArmor": "Unbranded Power Armor Sets -> World PA Frames, PA Vendors",
    "POOL::Raider_ARMO_Outfit": "Raider Outfits & Armor -> CW Raiders",
    "POOL::Raider_ARMO_Boss": "Raider Boss Armor -> CW Raider Bosses",
    "POOL::Raider_ARMO_PowerArmor": "Raider Power Armor -> Raider PA",
    "POOL::Gunner_ARMO_Outfit": "Gunner Outfits & Combat Armor -> Gunner Troopers",
    "POOL::Gunner_ARMO_Boss": "Gunner Officer Armor -> Gunner Commanders",
    "POOL::Gunner_ARMO_PowerArmor": "Gunner Power Armor -> Gunner PA",
    "POOL::BoS_ARMO_Scribe": "BoS Scribe Robes & Field Gear -> BoS Scribes",
    "POOL::BoS_ARMO_Pilot": "BoS Flight Suits -> BoS Pilots",
    "POOL::BoS_ARMO_Soldier": "BoS Combat Armor & Uniforms -> BoS Foot Soldiers",
    "POOL::BoS_ARMO_PowerArmor": "BoS Power Armor -> BoS PA Units",
    "POOL::Minutemen_ARMO_Outfit": "Minutemen Outfits & Armor -> Minutemen",
    "POOL::Railroad_ARMO_Outfit": "Railroad Armored Coats & Gear -> Railroad Agents",
    "POOL::Institute_ARMO_Synth": "Synth Armor -> Synths",
    "POOL::Institute_ARMO_Lab": "Institute Lab Coats -> Scientists",
    "POOL::Forged_ARMO_Outfit": "Forged Ironworker Gear -> Forged & One-Way into CW Raiders",
    "POOL::Operators_ARMO_Outfit": "Operators Suits -> NW Operators & One-Way into CW Raiders",
    "POOL::Disciples_ARMO_Outfit": "Disciples Blade Armor -> NW Disciples & One-Way into CW Raiders",
    "POOL::Pack_ARMO_Outfit": "Pack Colorful Gear -> NW Pack & One-Way into CW Raiders",
    "POOL::Trapper_ARMO_Body": "Trapper Body/Limb Gear (No Cage Helmet) -> Far Harbor Trappers & One-Way into CW Raiders",
    "POOL::Coastal_ARMO_Outfit": "Far Harbor Coastal Gear -> Harbormen & One-Way into CW Raiders",
}

MASTER_POOL_SUBSCRIPTIONS: Dict[str, List[Tuple[str, str, int, str]]] = {
    # --- Raiders & Forged ---
    "Fallout4.esm|0x0005E8E5": [
        ("Raider_Ball_Pistol", "faction", 1, ""), ("Raider_Ball_SMG", "faction", 1, ""),
        ("Raider_Ball_Shotgun", "faction", 1, ""), ("Raider_Ball_Rifle", "faction", 1, ""),
        ("Raider_Ener_Pistol", "faction", 1, ""),
        ("Gen_Ball_Pistol", "general", 1, ""), ("Gen_Ball_SMG", "general", 1, ""),
        ("Gen_Ball_Shotgun", "general", 1, ""), ("Gen_Ball_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x0023D8C9": [
        ("Raider_Ball_Rifle", "faction", 1, ""), ("Raider_Ener_Rifle", "faction", 1, ""),
        ("Gen_Ball_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x0023D8CA": [
        ("Raider_Ball_AutoRifle", "faction", 1, ""), ("Raider_Ball_SMG", "faction", 1, ""),
        ("Raider_Ball_Sniper", "faction", 1, ""),
        ("Gen_Ball_AutoRifle", "general", 1, ""), ("Gen_Ball_Sniper", "general", 1, ""),
    ],
    "Fallout4.esm|0x0005F42F": [
        ("Raider_Ball_Heavy", "faction", 1, ""), ("Forged_Fire", "fixed", 1, ""),
        ("Gen_Ball_Heavy", "general", 1, ""),
    ],
    "Fallout4.esm|0x000EB30E": [
        ("Raider_Ball_Melee", "faction", 1, ""), ("Gen_Ball_Melee", "general", 1, ""),
    ],
    "Fallout4.esm|0x0013A3B8": [
        ("Forged_Fire", "fixed", 3, ""), ("Raider_Ball_Heavy", "faction", 1, ""),
        ("Raider_Ball_Melee", "faction", 1, ""), ("Gen_Ball_Rifle", "general", 1, ""),
    ],
    # --- Gunners ---
    "Fallout4.esm|0x000FD39E": [
        ("Gunner_Ball_Pistol", "faction", 1, ""), ("Gunner_Ball_Shotgun", "faction", 1, ""),
        ("Gunner_Ball_Rifle", "faction", 1, ""), ("Gunner_Ener_Rifle", "faction", 1, ""),
        ("Gen_Ball_Pistol", "general", 1, ""), ("Gen_Ball_Shotgun", "general", 1, ""),
        ("Gen_Ball_Rifle", "general", 1, ""), ("Gen_Ener_Pistol", "general", 1, ""),
        ("Gen_Ener_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x000FD39F": [
        ("Gunner_Ball_SMG", "faction", 1, ""), ("Gunner_Ball_AutoRifle", "faction", 1, ""),
        ("Gunner_Ener_AutoRifle", "faction", 1, ""),
        ("Gen_Ball_SMG", "general", 1, ""), ("Gen_Ball_AutoRifle", "general", 1, ""),
        ("Gen_Ener_SMG", "general", 1, ""), ("Gen_Ener_AutoRifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00232869": [
        ("Gunner_Ball_Sniper", "faction", 1, ""), ("Gen_Ball_Sniper", "general", 1, ""),
        ("Gen_Ener_Sniper", "general", 1, ""),
    ],
    "Fallout4.esm|0x000FD3A0": [
        ("Gunner_Ball_Heavy", "faction", 1, ""), ("Gen_Ball_Heavy", "general", 1, ""),
        ("Gen_Ener_Heavy", "general", 1, ""),
    ],
    "Fallout4.esm|0x00247551": [
        ("Gunner_Ball_Rifle", "faction", 1, ""), ("Gunner_Ener_Rifle", "faction", 1, ""),
        ("Gen_Ener_Rifle", "general", 1, ""), ("Gen_Ball_Sniper", "general", 1, ""),
    ],
    # --- Brotherhood, Minutemen, Railroad, Institute, Triggermen, Super Mutants ---
    "Fallout4.esm|0x00076A1F": [
        ("BoS_Ener_Pistol", "faction", 1, ""), ("BoS_Ball_Pistol", "faction", 1, ""),
        ("Gen_Ener_Pistol", "general", 1, ""),
    ],
    "Fallout4.esm|0x00160154": [
        ("BoS_Ener_Rifle", "faction", 1, ""), ("BoS_Ball_Rifle", "faction", 1, ""),
        ("Gen_Ener_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00160155": [
        ("BoS_Ener_AutoRifle", "faction", 1, ""), ("BoS_Ball_AutoRifle", "faction", 1, ""),
        ("Gen_Ener_AutoRifle", "general", 1, ""), ("Gen_Ball_AutoRifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00160157": [
        ("BoS_Ener_Heavy", "faction", 1, ""), ("BoS_Ball_Heavy", "faction", 1, ""),
        ("Gen_Ener_Heavy", "general", 1, ""),
    ],
    "Fallout4.esm|0x001BF0B8": [
        ("Minutemen_Ball_Rifle", "faction", 1, ""),
        ("Gen_Ball_Pistol", "general", 1, ""), ("Gen_Ball_Shotgun", "general", 1, ""),
        ("Gen_Ball_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x001BF0B9": [
        ("Minutemen_Ball_AutoRifle", "faction", 1, ""),
        ("Gen_Ball_SMG", "general", 1, ""), ("Gen_Ball_AutoRifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00183303": [
        ("Railroad_Ball_Pistol", "faction", 1, ""), ("Railroad_Ball_SMG", "faction", 1, ""),
        ("Railroad_Ball_Rifle", "faction", 1, ""), ("Railroad_Ener_Pistol", "faction", 1, ""),
        ("Railroad_Ener_Rifle", "faction", 1, ""),
        ("Gen_Ball_Pistol", "general", 1, ""), ("Gen_Ball_SMG", "general", 1, ""),
        ("Gen_Ball_Rifle", "general", 1, ""), ("Gen_Ener_Pistol", "general", 1, ""),
        ("Gen_Ener_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x001A7777": [
        ("Institute_Ener_Pistol", "faction", 1, ""), ("Institute_Ener_Rifle", "faction", 1, ""),
        ("Institute_Ener_AutoRifle", "faction", 1, ""),
    ],
    "Fallout4.esm|0x00176196": [("Institute_Ener_Heavy", "faction", 1, "")],
    "Fallout4.esm|0x00188B20": [
        ("Triggerman_Ball_SMG", "faction", 1, ""),
        ("Gen_Ball_SMG", "general", 1, ""), ("Gen_Ball_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x0017412E": [
        ("Triggerman_Ball_Pistol", "faction", 1, ""), ("Gen_Ball_Pistol", "general", 1, ""),
    ],
    "Fallout4.esm|0x000EDCCD": [
        ("SuperMutant_Ball_AutoRifle", "faction", 1, ""), ("Gen_Ball_AutoRifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00146153": [
        ("SuperMutant_Ball_Rifle", "faction", 1, ""), ("Gen_Ball_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00109248": [
        ("SuperMutant_Ball_Heavy", "faction", 1, ""), ("Gen_Ball_Heavy", "general", 1, ""),
    ],
    # --- Settlers, Vendors & Loot ---
    "Fallout4.esm|0x00067391": [
        ("Gen_Ball_Pistol", "fixed", 1, ""), ("Gen_Ball_Shotgun", "fixed", 1, ""),
        ("Gen_Ball_Rifle", "fixed", 1, ""),
    ],
    "Fallout4.esm|0x002049DD": [
        ("Gen_Ball_Pistol", "fixed", 1, ""), ("Gen_Ball_SMG", "fixed", 1, ""),
        ("Gen_Ball_Shotgun", "fixed", 1, ""), ("Gen_Ball_Rifle", "fixed", 1, ""),
        ("Gen_Ball_AutoRifle", "fixed", 1, ""),
    ],
    "Fallout4.esm|0x0008531F": [
        ("Gen_Ball_Sniper", "fixed", 1, ""), ("Gen_Ener_Pistol", "fixed", 1, ""),
        ("Gen_Ener_SMG", "fixed", 1, ""), ("Gen_Ener_Shotgun", "fixed", 1, ""),
        ("Gen_Ener_Rifle", "fixed", 1, ""), ("Gen_Ener_AutoRifle", "fixed", 1, ""),
        ("Gen_Ener_Sniper", "fixed", 1, ""),
    ],
    "Fallout4.esm|0x00153515": [("Gen_Ball_Melee", "fixed", 1, "")],
    "Fallout4.esm|0x000673AF": [
        ("Gen_Ball_Heavy", "fixed", 1, ""), ("Gen_Ener_Heavy", "fixed", 1, ""),
        ("Gen_Ball_Sniper", "fixed", 1, ""),
    ],
    # --- DLC Raider Ecosystems ---
    "DLCRobot.esm|0x00008B8C": [
        ("Raider_Ball_Rifle", "fixed", 2, "DLCRobot.esm"), ("Raider_Ball_AutoRifle", "fixed", 2, "DLCRobot.esm"),
        ("Gen_Ball_Rifle", "fixed", 1, "DLCRobot.esm"), ("Gen_Ball_AutoRifle", "fixed", 1, "DLCRobot.esm"),
    ],
    "DLCCoast.esm|0x000207E8": [
        ("Raider_Ball_Shotgun", "fixed", 2, "DLCCoast.esm"), ("Raider_Ball_Rifle", "fixed", 2, "DLCCoast.esm"),
        ("Gen_Ball_Shotgun", "fixed", 1, "DLCCoast.esm"), ("Gen_Ball_Rifle", "fixed", 1, "DLCCoast.esm"),
    ],
    "DLCNukaWorld.esm|0x00023E59": [
        ("Raider_Ball_Sniper", "fixed", 3, "DLCNukaWorld.esm"), ("Raider_Ball_AutoRifle", "fixed", 2, "DLCNukaWorld.esm"),
        ("Gen_Ball_Sniper", "fixed", 1, "DLCNukaWorld.esm"), ("Gen_Ball_AutoRifle", "fixed", 1, "DLCNukaWorld.esm"),
    ],
    "DLCNukaWorld.esm|0x00023E5A": [
        ("Raider_Ball_Melee", "fixed", 2, "DLCNukaWorld.esm"), ("Raider_Ball_Rifle", "fixed", 2, "DLCNukaWorld.esm"),
        ("Gen_Ball_Rifle", "fixed", 1, "DLCNukaWorld.esm"),
    ],
    "DLCNukaWorld.esm|0x00023E5B": [
        ("Raider_Ball_AutoRifle", "fixed", 2, "DLCNukaWorld.esm"), ("Raider_Ball_Shotgun", "fixed", 2, "DLCNukaWorld.esm"),
        ("Gen_Ball_AutoRifle", "fixed", 1, "DLCNukaWorld.esm"),
    ],
    # --- Armor Master Pool Subscriptions ---
    "Fallout4.esm|0x0019C0D8": [
        ("Raider_ARMO_Outfit", "faction", 1, ""), ("Gen_ARMO_Wasteland", "general", 1, ""),
        ("Forged_ARMO_Outfit", "fixed", 1, ""),
        ("Operators_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm"),
        ("Disciples_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm"),
        ("Pack_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm"),
        ("Trapper_ARMO_Body", "fixed", 1, "DLCCoast.esm"),
        ("Coastal_ARMO_Outfit", "fixed", 1, "DLCCoast.esm"),
    ],
    "Fallout4.esm|0x000DF24A": [
        ("Raider_ARMO_Boss", "faction", 1, ""), ("Forged_ARMO_Outfit", "fixed", 1, ""),
        ("Operators_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm"),
        ("Disciples_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm"),
        ("Pack_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm"),
    ],
    "Fallout4.esm|0x00153393": [("Raider_ARMO_PowerArmor", "faction", 1, "")],
    "Fallout4.esm|0x0013A3B7": [("Forged_ARMO_Outfit", "fixed", 1, "")],
    "Fallout4.esm|0x000FD39C": [("Gunner_ARMO_Outfit", "faction", 1, ""), ("Gen_ARMO_Tactical", "general", 1, "")],
    "Fallout4.esm|0x00247556": [("Gunner_ARMO_Boss", "faction", 1, ""), ("Gen_ARMO_Tactical", "general", 1, "")],
    "Fallout4.esm|0x0022B61A": [("Gunner_ARMO_PowerArmor", "faction", 1, "")],
    "Fallout4.esm|0x0016BAD3": [("BoS_ARMO_Scribe", "faction", 1, "")],
    "Fallout4.esm|0x0012BC99": [("BoS_ARMO_Pilot", "faction", 1, "")],
    "Fallout4.esm|0x00076A28": [("BoS_ARMO_Soldier", "faction", 1, ""), ("Gen_ARMO_Tactical", "general", 1, "")],
    "Fallout4.esm|0x000B23D2": [("Minutemen_ARMO_Outfit", "faction", 1, ""), ("Gen_ARMO_Wasteland", "general", 1, "")],
    "Fallout4.esm|0x001BF0CC": [("Minutemen_ARMO_Outfit", "faction", 1, ""), ("Gen_ARMO_Wasteland", "general", 1, "")],
    "Fallout4.esm|0x001ABC6B": [("Railroad_ARMO_Outfit", "faction", 1, ""), ("Gen_ARMO_Wasteland", "general", 1, "")],
    "Fallout4.esm|0x0020DE46": [("Railroad_ARMO_Outfit", "faction", 1, ""), ("Gen_ARMO_Civilian", "general", 1, "")],
    "Fallout4.esm|0x0022E2FB": [("Institute_ARMO_Synth", "faction", 1, "")],
    "Fallout4.esm|0x001A6B10": [("Institute_ARMO_Lab", "faction", 1, "")],
    "Fallout4.esm|0x00067390": [("Gen_ARMO_Civilian", "fixed", 1, "")],
    "Fallout4.esm|0x0009AC3F": [("Gen_ARMO_Wasteland", "fixed", 1, ""), ("Gen_ARMO_Tactical", "fixed", 1, "")],
    "Fallout4.esm|0x00075966": [
        ("Gen_ARMO_Civilian", "fixed", 1, ""), ("Gen_ARMO_Wasteland", "fixed", 1, ""),
        ("Gen_ARMO_Tactical", "fixed", 1, ""),
    ],
    "Fallout4.esm|0x0018AE53": [("Gen_ARMO_PowerArmor", "fixed", 1, ""), ("BoS_ARMO_PowerArmor", "fixed", 1, "")],
    "Fallout4.esm|0x00137824": [("Gen_ARMO_PowerArmor", "fixed", 1, "")],
    "DLCCoast.esm|0x000207EA": [("Trapper_ARMO_Body", "fixed", 1, "DLCCoast.esm")],
    "DLCCoast.esm|0x00048859": [("Coastal_ARMO_Outfit", "fixed", 1, "DLCCoast.esm")],
    "DLCNukaWorld.esm|0x00023E5C": [("Operators_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm")],
    "DLCNukaWorld.esm|0x00023E5D": [("Disciples_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm")],
    "DLCNukaWorld.esm|0x00023E5E": [("Pack_ARMO_Outfit", "fixed", 1, "DLCNukaWorld.esm")],
}

AP_KYWD_TO_SLOT: Dict[str, str] = {
    "Fallout4.esm|0x00022499": "scope",
    "Fallout4.esm|0x00024F55": "muzzle",
    "Fallout4.esm|0x00024F56": "barrel",
    "Fallout4.esm|0x00024F57": "grip",
    "Fallout4.esm|0x00024F58": "magazine",
    "Fallout4.esm|0x0005E5B4": "receiver",
    "Fallout4.esm|0x00185B40": "material",
    "Fallout4.esm|0x000B34A6": "lining",
}

SLOT_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "scope": ("scope", "optic", "sight", "reflex", "recon"),
    "muzzle": ("muzzle", "suppressor", "silencer", "comp", "brake", "bayonet"),
    "barrel": ("barrel", "handguard", "shroud"),
    "grip": ("grip", "stock", "chassis"),
    "magazine": ("mag", "magazine", "drum", "clip"),
    "receiver": ("receiver", "auto", "semi", "bolt", "caliber", "chamber"),
    "material": ("material", "paint", "skin", "camo", "finish", "decal"),
    "accessory": ("bandolier", "pouch", "holster", "rig", "backpack", "bag", "strap", "satchel"),
    "lining": ("lining", "weave", "padding", "plate", "misc"),
}

_FID_TO_LABEL: Dict[str, str] = {
    fid: lbl for lbl, fid in WEAPON_LISTS + ARMOR_LISTS + CREATURE_LISTS
}
_FID_TO_LABEL.update({k: v.split(" -> ")[0] for k, v in POOL_DESCRIPTIONS.items()})

_WEAPON_FIDS = {fid for _, fid in WEAPON_LISTS}
_ARMOR_FIDS = {fid for _, fid in ARMOR_LISTS}
_CREATURE_FIDS = {fid for _, fid in CREATURE_LISTS}

_TIERS = {
    "early": {"tier": "early", "level": 1, "chance": 0},
    "mid": {"tier": "mid", "level": 15, "chance": 25},
    "late": {"tier": "late", "level": 30, "chance": 50},
}


def load_wizard_addons() -> tuple:
    addon_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "addons")
    mirrors, flavors, kw_rules, ex_rules, strip_cfg = {}, [], [], [], {}
    if not os.path.isdir(addon_dir):
        return mirrors, flavors, kw_rules, ex_rules, strip_cfg
    for fn in sorted(os.listdir(addon_dir)):
        if not fn.lower().endswith(".json"):
            continue
        try:
            with open(os.path.join(addon_dir, fn), encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            continue

        def _append_group_items(target_list, grp_name, new_items):
            existing = {fid for _, fid in target_list}
            for x in new_items:
                if isinstance(x, (list, tuple)) and len(x) >= 2:
                    fid_str, lbl_str = str(x[0]), str(x[1])
                    if fid_str not in existing:
                        full_lbl = f"[{grp_name}] {lbl_str}"
                        target_list.append((full_lbl, fid_str))
                        _FID_TO_LABEL[fid_str] = full_lbl
                        existing.add(fid_str)

        for grp, items in cfg.get("weapon_lists", {}).items():
            _append_group_items(WEAPON_LISTS, grp, items)
        for grp, items in cfg.get("armor_lists", {}).items():
            _append_group_items(ARMOR_LISTS, grp, items)
        for grp, items in cfg.get("creature_lists", {}).items():
            _append_group_items(CREATURE_LISTS, grp, items)
        for pool_id, desc in cfg.get("virtual_pools", {}).items():
            pid = pool_id if pool_id.startswith("POOL::") else f"POOL::{pool_id}"
            POOL_DESCRIPTIONS[pid] = str(desc)
            _FID_TO_LABEL[pid] = str(desc).split(" -> ")[0]
        for m_fid, subs in cfg.get("pool_subscriptions", {}).items():
            for entry in subs:
                if isinstance(entry, (list, tuple)) and len(entry) >= 3:
                    MASTER_POOL_SUBSCRIPTIONS.setdefault(m_fid, []).append(
                        (str(entry[0]), str(entry[1]), int(entry[2]), str(entry[3]) if len(entry) > 3 else "")
                    )
        for fac, pair in cfg.get("faction_ratios", {}).items():
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                DEFAULT_FACTION_RATIOS[str(fac)] = (int(pair[0]), int(pair[1]))
        for src_fid, dst_fids in cfg.get("mirror_rules", {}).items():
            mirrors.setdefault(src_fid, []).extend(dst_fids)
        if cfg.get("regional_flavors"):
            flavors.extend(cfg["regional_flavors"])
        if cfg.get("keyword_rules"):
            kw_rules.extend(cfg["keyword_rules"])
        if cfg.get("exclude_rules"):
            ex_rules.extend(cfg["exclude_rules"])
        if cfg.get("strip_ported_weapons", {}).get("enabled"):
            strip_cfg = cfg["strip_ported_weapons"]
    return mirrors, flavors, kw_rules, ex_rules, strip_cfg


ADDON_MIRRORS, ADDON_FLAVORS, ADDON_KW_RULES, ADDON_EX_RULES, ADDON_STRIP_CFG = load_wizard_addons()

SUPERMUTANT_EQUALITY_POOLS: Dict[str, List[Tuple[str, str, int, str]]] = {
    "Fallout4.esm|0x000EDCCD": [
        ("SuperMutant_Ball_SMG", "faction", 1, ""),
        ("SuperMutant_Ener_AutoRifle", "faction", 1, ""),
        ("Gen_Ball_SMG", "general", 1, ""),
        ("Gen_Ener_AutoRifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00146153": [
        ("SuperMutant_Ball_Pistol", "faction", 1, ""),
        ("SuperMutant_Ball_Shotgun", "faction", 1, ""),
        ("SuperMutant_Ener_Rifle", "faction", 1, ""),
        ("Gen_Ball_Pistol", "general", 1, ""),
        ("Gen_Ball_Shotgun", "general", 1, ""),
        ("Gen_Ener_Rifle", "general", 1, ""),
    ],
    "Fallout4.esm|0x00109248": [
        ("SuperMutant_Ener_Heavy", "faction", 1, ""),
        ("Gen_Ener_Heavy", "general", 1, ""),
    ],
}


def has_supermutant_animation_unlock(active_plugins: set = None, active_mods: list = None) -> bool:
    """Detect if Super Mutant Equality or a Super Mutant animation-unlocking mod is active."""
    tokens = ("supermutantequality", "super mutant equality", "supermutantweapon", "supermutantanims", "mutant equality")
    for p in (active_plugins or ()):
        if any(t in p.lower() for t in tokens):
            return True
    for m in (active_mods or ()):
        if any(t in m.lower() for t in tokens):
            return True
    return False

