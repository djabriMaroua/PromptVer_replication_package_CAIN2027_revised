"""
Held-out few-shot pools: four (input, output) pairs per class, deterministic order.

P1 uses the first example per class; P2 uses the first three.
"""

from __future__ import annotations

# TREC coarse_label: 0=ABBR, 1=ENTY, 2=DESC, 3=HUM, 4=LOC, 5=NUM
EXAMPLES_TREC: dict[int, list[dict[str, str]]] = {
    0: [
        {"input": "What does CPU stand for?", "output": "ABBR"},
        {"input": "What is the full form of DNA?", "output": "ABBR"},
        {"input": "What does UN mean?", "output": "ABBR"},
        {"input": "What is HTTP short for?", "output": "ABBR"},
    ],
    1: [
        {"input": "What is the speed of light?", "output": "ENTY"},
        {"input": "What is photosynthesis?", "output": "ENTY"},
        {"input": "What is the boiling point of water?", "output": "ENTY"},
        {"input": "What is gravity?", "output": "ENTY"},
    ],
    2: [
        {"input": "What is the theory of relativity?", "output": "DESC"},
        {"input": "What is democracy?", "output": "DESC"},
        {"input": "What is recursion in programming?", "output": "DESC"},
        {"input": "What is a metaphor?", "output": "DESC"},
    ],
    3: [
        {"input": "Who invented the telephone?", "output": "HUM"},
        {"input": "Who wrote Hamlet?", "output": "HUM"},
        {"input": "Who was the first person on the Moon?", "output": "HUM"},
        {"input": "Who discovered penicillin?", "output": "HUM"},
    ],
    4: [
        {"input": "Where is the Eiffel Tower?", "output": "LOC"},
        {"input": "Where is Mount Everest?", "output": "LOC"},
        {"input": "Where is the Amazon River?", "output": "LOC"},
        {"input": "Where is Tokyo?", "output": "LOC"},
    ],
    5: [
        {"input": "How many feet are in a mile?", "output": "NUM"},
        {"input": "What is two plus two?", "output": "NUM"},
        {"input": "How many sides does a triangle have?", "output": "NUM"},
        {"input": "What is the square root of 16?", "output": "NUM"},
    ],
}

# DBPedia 14 classes in label order (0..13)
_DB_LABELS: list[str] = [
    "Company",
    "EducationalInstitution",
    "Artist",
    "Athlete",
    "OfficeHolder",
    "MeanOfTransportation",
    "Building",
    "NaturalPlace",
    "Village",
    "Animal",
    "Plant",
    "Album",
    "Film",
    "WrittenWork",
]

EXAMPLES_DBPEDIA: dict[int, list[dict[str, str]]] = {
    0: [
        {"input": "Apple Inc. designs consumer electronics.", "output": "Company"},
        {"input": "Microsoft is a software company.", "output": "Company"},
        {"input": "Toyota manufactures vehicles worldwide.", "output": "Company"},
        {"input": "Amazon operates an online marketplace.", "output": "Company"},
    ],
    1: [
        {"input": "MIT is a research university in Cambridge.", "output": "EducationalInstitution"},
        {"input": "Harvard is an Ivy League school.", "output": "EducationalInstitution"},
        {"input": "Stanford is located in California.", "output": "EducationalInstitution"},
        {"input": "Oxford is one of the oldest universities.", "output": "EducationalInstitution"},
    ],
    2: [
        {"input": "Picasso was a Spanish painter.", "output": "Artist"},
        {"input": "Taylor Swift is a singer-songwriter.", "output": "Artist"},
        {"input": "Miles Davis was a jazz trumpeter.", "output": "Artist"},
        {"input": "Frida Kahlo painted self-portraits.", "output": "Artist"},
    ],
    3: [
        {"input": "Serena Williams won multiple Grand Slam titles.", "output": "Athlete"},
        {"input": "Michael Jordan played professional basketball.", "output": "Athlete"},
        {"input": "Usain Bolt set world records in sprinting.", "output": "Athlete"},
        {"input": "Simone Biles competes in artistic gymnastics.", "output": "Athlete"},
    ],
    4: [
        {"input": "Abraham Lincoln was the 16th U.S. president.", "output": "OfficeHolder"},
        {"input": "Angela Merkel served as German chancellor.", "output": "OfficeHolder"},
        {"input": "Nelson Mandela was president of South Africa.", "output": "OfficeHolder"},
        {"input": "Jacinda Ardern was prime minister of New Zealand.", "output": "OfficeHolder"},
    ],
    5: [
        {"input": "The Boeing 747 is a wide-body jet airliner.", "output": "MeanOfTransportation"},
        {"input": "The Shinkansen is a high-speed train in Japan.", "output": "MeanOfTransportation"},
        {"input": "The Titanic was a passenger ship.", "output": "MeanOfTransportation"},
        {"input": "A Tesla Model S is an electric car.", "output": "MeanOfTransportation"},
    ],
    6: [
        {"input": "The Empire State Building is in Manhattan.", "output": "Building"},
        {"input": "The Colosseum is an ancient amphitheater in Rome.", "output": "Building"},
        {"input": "The Sydney Opera House has distinctive shell roofs.", "output": "Building"},
        {"input": "Notre-Dame is a cathedral in Paris.", "output": "Building"},
    ],
    7: [
        {"input": "The Grand Canyon is a steep-sided canyon.", "output": "NaturalPlace"},
        {"input": "The Sahara is a large desert.", "output": "NaturalPlace"},
        {"input": "Lake Baikal is the deepest freshwater lake.", "output": "NaturalPlace"},
        {"input": "The Great Barrier Reef is off the coast of Australia.", "output": "NaturalPlace"},
    ],
    8: [
        {"input": "Kyoto is a city known for temples.", "output": "Village"},
        {"input": "Stratford-upon-Avon is associated with Shakespeare.", "output": "Village"},
        {"input": "Avignon hosted popes in the 14th century.", "output": "Village"},
        {"input": "Salzburg is Mozart's birthplace.", "output": "Village"},
    ],
    9: [
        {"input": "The giant panda eats bamboo.", "output": "Animal"},
        {"input": "The monarch butterfly migrates long distances.", "output": "Animal"},
        {"input": "The blue whale is the largest animal.", "output": "Animal"},
        {"input": "The octopus has eight arms.", "output": "Animal"},
    ],
    10: [
        {"input": "Oak trees produce acorns.", "output": "Plant"},
        {"input": "Bamboo grows very quickly.", "output": "Plant"},
        {"input": "The rose is a common ornamental flower.", "output": "Plant"},
        {"input": "Wheat is a staple cereal crop.", "output": "Plant"},
    ],
    11: [
        {"input": "Abbey Road is a famous Beatles album.", "output": "Album"},
        {"input": "Kind of Blue is a Miles Davis record.", "output": "Album"},
        {"input": "Thriller is one of the best-selling albums.", "output": "Album"},
        {"input": "Back in Black is an AC/DC album.", "output": "Album"},
    ],
    12: [
        {"input": "Casablanca is a classic romance film.", "output": "Film"},
        {"input": "The Godfather depicts an organized crime family.", "output": "Film"},
        {"input": "Spirited Away is a Studio Ghibli animated film.", "output": "Film"},
        {"input": "Parasite won the Academy Award for Best Picture.", "output": "Film"},
    ],
    13: [
        {"input": "Pride and Prejudice is a novel by Jane Austen.", "output": "WrittenWork"},
        {"input": "1984 is a dystopian novel by Orwell.", "output": "WrittenWork"},
        {"input": "Hamlet is a tragedy by Shakespeare.", "output": "WrittenWork"},
        {"input": "One Hundred Years of Solitude is a landmark novel.", "output": "WrittenWork"},
    ],
}


def dbpedia_label_str(label_int: int) -> str:
    """Map DBPedia label index to category string."""
    return _DB_LABELS[label_int]
