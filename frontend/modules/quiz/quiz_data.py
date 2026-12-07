"""Quiz content for the MINDSPACE Mini-Quiz section.

Each question lists its options in a fixed order and gives the index of the
right one. When ``fixed`` is True the options keep that order (numbers, years,
units). Otherwise they are shuffled every time a quiz starts.
"""
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Question:
    text: str
    options: List[str]
    answer: int
    why: str
    fixed: bool = False


@dataclass(frozen=True)
class Quiz:
    id: str
    title: str
    desc: str
    minutes: int
    questions: List[Question] = field(default_factory=list)


QUIZZES: List[Quiz] = [
    Quiz("math", "Mathematics", "Arithmetic, percentages and a little algebra.", 2, [
        Question("What is 12 × 12?", ["124", "132", "144", "148"], 2,
                 "12 × 12 = 144, a perfect square.", True),
        Question("What is the square root of 81?", ["7", "8", "9", "10"], 2,
                 "9 × 9 = 81.", True),
        Question("What is 15% of 200?", ["15", "20", "30", "35"], 2,
                 "10% of 200 is 20 and 5% is 10, so 15% is 30.", True),
        Question("What do the interior angles of a triangle add up to?",
                 ["90°", "180°", "270°", "360°"], 1,
                 "In any flat triangle the three angles sum to 180°.", True),
        Question("Solve for x: 3x + 5 = 20", ["3", "4", "5", "6"], 2,
                 "Subtract 5 to get 3x = 15, then divide by 3 to get x = 5.", True),
        Question("Which of these numbers is prime?", ["51", "57", "59", "63"], 2,
                 "51 = 3 × 17, 57 = 3 × 19 and 63 = 7 × 9. Only 59 has no "
                 "divisors besides 1 and itself.", True),
    ]),
    Quiz("science", "Science", "Chemistry, physics and the solar system.", 2, [
        Question("What is the chemical formula of water?",
                 ["CO2", "H2O", "O2", "NaCl"], 1,
                 "Each water molecule has two hydrogen atoms and one oxygen atom."),
        Question("Which planet is known as the Red Planet?",
                 ["Venus", "Mars", "Jupiter", "Mercury"], 1,
                 "Iron oxide (rust) in the soil gives Mars its red colour."),
        Question("Which gas do plants absorb for photosynthesis?",
                 ["Oxygen", "Nitrogen", "Carbon dioxide", "Hydrogen"], 2,
                 "Plants take in carbon dioxide and release oxygen."),
        Question("Which of these is the hardest natural material?",
                 ["Quartz", "Diamond", "Topaz", "Granite"], 1,
                 "Diamond rates 10 on the Mohs hardness scale, the highest."),
        Question("Which particle carries a negative electric charge?",
                 ["Proton", "Neutron", "Electron", "Photon"], 2,
                 "Electrons are negative, protons are positive and neutrons "
                 "have no charge."),
        Question("About how fast does light travel in a vacuum?",
                 ["3,000 km/s", "30,000 km/s", "300,000 km/s", "3,000,000 km/s"], 2,
                 "Light covers roughly 300,000 km every second.", True),
    ]),
    Quiz("world", "History and Geography", "Key dates, places and people.", 2, [
        Question("In which year did the French Revolution begin?",
                 ["1689", "1789", "1815", "1848"], 1,
                 "The Bastille was stormed on 14 July 1789.", True),
        Question("What is the capital of Australia?",
                 ["Sydney", "Melbourne", "Canberra", "Perth"], 2,
                 "Canberra was purpose-built as the capital, between Sydney "
                 "and Melbourne."),
        Question("Which is the largest ocean on Earth?",
                 ["Atlantic", "Indian", "Arctic", "Pacific"], 3,
                 "The Pacific covers about a third of the planet's surface."),
        Question("Which ancient city near modern Tunis was Rome's great rival?",
                 ["Carthage", "Alexandria", "Troy", "Sparta"], 0,
                 "Carthage fought Rome in the Punic Wars, including the "
                 "campaigns of Hannibal."),
        Question("Who was the first person to walk on the Moon?",
                 ["Yuri Gagarin", "Neil Armstrong", "Buzz Aldrin", "Michael Collins"], 1,
                 "Neil Armstrong stepped onto the Moon on 20 July 1969 during "
                 "Apollo 11."),
        Question("Which river is traditionally considered the longest in Africa?",
                 ["Congo", "Niger", "Nile", "Zambezi"], 2,
                 "The Nile stretches about 6,650 km, though its exact length "
                 "is debated."),
    ]),
    Quiz("python", "Python Basics", "The tools behind MINDSPACE itself.", 4, [
        Question("Which function displays text on screen in Python?",
                 ["echo()", "print()", "show()", "write()"], 1,
                 "print() sends its arguments to standard output."),
        Question("Which of these is a Python list?",
                 ["(1, 2, 3)", "{1, 2, 3}", "[1, 2, 3]", "<1, 2, 3>"], 2,
                 "Square brackets make a list. Parentheses make a tuple and "
                 "braces make a set."),
        Question("What does JSON stand for?",
                 ["JavaScript Object Notation", "Java Standard Output Name",
                  "Joined Script Object Network", "JavaScript Online Node"], 0,
                 "JSON is a lightweight text format for storing structured "
                 "data, such as saved tasks."),
        Question("Which library is Python's standard toolkit for desktop windows?",
                 ["Tkinter", "Pandas", "NumPy", "Flask"], 0,
                 "Tkinter ships with Python and builds desktop interfaces."),
        Question('What does len("MindSpace") return?', ["8", "9", "10", "11"], 1,
                 "M-i-n-d-S-p-a-c-e is nine characters.", True),
        Question("Which module provides date and time classes?",
                 ["datetime", "random", "string", "math"], 0,
                 "datetime offers date, time and timedelta for planning and "
                 "deadlines."),
        Question("What does print(type(3.14)) show?",
                 ["<class 'int'>", "<class 'float'>", "<class 'str'>", "<class 'double'>"], 1,
                 "Numbers with a decimal point are floats. Python has no separate "
                 "double type."),
        Question("Which keyword defines a function in Python?",
                 ["func", "function", "def", "define"], 2,
                 "def starts a function definition, for example def add(a, b):."),
        Question("What does range(3) produce?",
                 ["0, 1, 2", "1, 2, 3", "0, 1, 2, 3", "3"], 0,
                 "range(3) counts from 0 and stops before 3."),
        Question("Which data type stores key-value pairs?",
                 ["list", "tuple", "dict", "set"], 2,
                 "A dict maps keys to values, like {\"task\": \"revise\"}."),
        Question("What is the result of 7 // 2?", ["3.5", "3", "4", "3.0"], 1,
                 "// is floor division. It divides and rounds down to a whole number.",
                 True),
        Question("Which symbol starts a comment in Python?", ["//", "#", "/*", "--"], 1,
                 "Everything after # on a line is ignored by Python."),
    ]),
    Quiz("java", "Java Basics", "Syntax, types and object-oriented ideas.", 4, [
        Question("Which method is the entry point of a Java program?",
                 ["public static void main(String[] args)", "public void start()",
                  "static void run()", "public int init()"], 0,
                 "The JVM starts every Java application by calling main."),
        Question("Which keyword creates a new object in Java?",
                 ["new", "create", "make", "alloc"], 0,
                 "new allocates the object and calls its constructor."),
        Question("How many bits does a Java int use?",
                 ["8 bits", "16 bits", "32 bits", "64 bits"], 2,
                 "An int is always 32 bits in Java, on every platform.", True),
        Question("Which of these is NOT a primitive type in Java?",
                 ["int", "boolean", "String", "char"], 2,
                 "String is a class. int, boolean and char are primitives."),
        Question("Which keyword makes a class inherit from another class?",
                 ["implements", "extends", "inherits", "super"], 1,
                 "A class extends one parent class. implements is for interfaces."),
        Question("What does JVM stand for?",
                 ["Java Virtual Machine", "Java Variable Method",
                  "Joint Virtual Module", "Java Verified Machine"], 0,
                 "The Java Virtual Machine runs compiled Java bytecode."),
        Question("Which statement prints a line of text in Java?",
                 ['System.out.println("Hi");', 'print("Hi");', 'echo "Hi";',
                  'Console.WriteLine("Hi");'], 0,
                 "System.out.println writes text followed by a new line."),
        Question("What is the default value of an int field in a class?",
                 ["0", "null", "1", "undefined"], 0,
                 "Numeric fields start at 0. Local variables have no default."),
        Question("Which collection does not allow duplicate elements?",
                 ["ArrayList", "LinkedList", "HashSet", "Vector"], 2,
                 "A Set keeps each element only once. Lists allow duplicates."),
        Question("What is the file extension of compiled Java bytecode?",
                 [".java", ".class", ".exe", ".py"], 1,
                 "javac turns Main.java into Main.class."),
        Question("Which keyword stops a class from being subclassed?",
                 ["static", "final", "abstract", "private"], 1,
                 "A final class cannot be extended, for example String."),
        Question("How do you create an array of 5 integers in Java?",
                 ["int[] a = new int[5];", "int a[5];", "array<int> a(5);", "int a = [5];"], 0,
                 "Java arrays are objects, so they are created with new and a length."),
    ]),
    Quiz("focus", "Time Management", "Planning, focus and good study habits.", 2, [
        Question("How long is a standard Pomodoro focus session?",
                 ["10 minutes", "25 minutes", "45 minutes", "60 minutes"], 1,
                 "The classic Pomodoro is 25 minutes of focus followed by a "
                 "5 minute break.", True),
        Question("In the Eisenhower matrix, what do you do with a task that is "
                 "urgent and important?",
                 ["Delete it", "Delegate it", "Do it first", "Schedule it for later"], 2,
                 "Urgent and important tasks come first. Important but not "
                 "urgent tasks get scheduled."),
        Question("What is time blocking?",
                 ["Blocking distracting websites",
                  "Giving each task a fixed slot in your calendar",
                  "Skipping breaks to finish early", "Doing every task at once"], 1,
                 "Time blocking reserves specific slots for specific tasks so "
                 "nothing is left to chance."),
        Question('In SMART goals, what does the "M" stand for?',
                 ["Motivated", "Measurable", "Manageable", "Mandatory"], 1,
                 "SMART stands for Specific, Measurable, Achievable, Relevant "
                 "and Time-bound."),
        Question('What does the "eat the frog" tip recommend?',
                 ["Finish the easiest tasks first", "Do your hardest task first",
                  "Take a long lunch", "Sort tasks alphabetically"], 1,
                 "Tackle the task you most want to avoid early, while your "
                 "energy is highest."),
        Question("What does frequent task switching usually do?",
                 ["Improves focus", "Costs time and raises errors",
                  "Has no effect", "Doubles your speed"], 1,
                 "Each switch carries a refocusing cost, so work usually takes "
                 "longer and has more mistakes."),
    ]),
]


def get_quiz(quiz_id: str) -> Quiz:
    for quiz in QUIZZES:
        if quiz.id == quiz_id:
            return quiz
    raise KeyError(quiz_id)
