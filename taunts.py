import random

ROAST = {
    "mild": [
        "Bruh... that move had no business being played 💀",
        "Small slip, big stupidity. Classic you 🗿",
        "Damn, even the pawns are embarrassed 🤡",
        "Not a blunder, just a very confident mistake 😒 ",
    ],
    "big": [
        "Ya khra , what was that?! Your opponent said thank you yaaa 🤬",
        "Bro really thought that was a plan 🤡",
        "Tooooz Your piece walked into that like it had an appointment 💩",
        "That's not chess, that's charity work a9am a yaghyoul 🖕",
    ],
    "huge": [
        "Hahahaha WHAT THE FUCK WAS THAT?! 🤬💀 Your king is filing a complaint",
        "Zihahahah Congratulations, you invented a new way to lose 🤡",
        "Hahaha amchi 🤬 nta Machi ta3 chess  ya chkopi 🤡",
        "Pffff Even a random move generator is crying for you 🗿",
    ],
}

PRAISE = {
    "good": [
        "Clean move. Respect 😎",
        "Not bad at all, you're cooking 🔥",
    ],
    "great": [
        "Piiiiiiii 9tal Only move found! Who ARE you?! 🔥🗿",
        "Damn, that was cold. Nice one 😎🔥",
    ],
    "brilliant": [
        "Oooooh chikh BRILLIANT!! Absolute cinema, GM energy 🤯👑🔥",
        " This is the move that makes legends. Sheesh 🗿👑💎",
    ],
}

def roast(tier):
    return random.choice(ROAST[tier])

def praise(tier):
    return random.choice(PRAISE[tier])
