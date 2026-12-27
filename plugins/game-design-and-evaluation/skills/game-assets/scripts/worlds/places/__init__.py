"""The places themselves, one file for each. To add one, put a file here, or bring one of your own with --with. Nothing else has to know of it.

It's asked for by the name of its file, so claw_machine.py is claw-machine. It brings two things.

ABOUT, plain values that are read without running the file:
    title, says         its name for people, and the place in a sentence
    light, shows, words what lights the model, what that is good for testing, and the words people may look for it by
    sizes               how large a model may be in metres, from and to. Beside a larger one the whole place is drawn larger, and beside a smaller one smaller. With the same number twice it
                        always fits the model, as a machine does that has to take hold of it
    view                its best side: from how many degrees round and up, through what lens, how much of the picture the model fills, how far the picture is slid left and low, and how
                        far the lens is stopped down where what's far off has to be sharp, 2 unless it says so. arc, where it's open to one side only: how many degrees a camera has to go
                        round in, half of them to either side of the best one. even, where all of it has to be in the picture, as a machine: the least share of its length that a thin model
                        counts for, as 0.8, so that the picture stays the same round every model
    seconds             how long its own loop takes, from 12 to 30
    costs               memory on the graphics card in GB, and seconds to build it and to draw a picture
    dusty               True where dust hangs in its air in many layers, for whoever draws it
    hides               what can be hidden in it: a name and what it is, for each
    also                other lights it comes in, or other ways it can end, by the end of their names, each with whatever differs from the above. place.light says which one is wanted. With
                        ending=True it's the same place that only ends otherwise, so it isn't drawn again where somebody looks at all there are
    pack                what it can use out of an extra pack, as pack.find() names it
    carries             what it does with the model, in a sentence, where the model doesn't just stand there. It hangs on place.model then, an empty at the middle of the floor, and the place
                        moves that like anything else of its own. In a film the camera stands still, and the model does nothing by itself
    others              what it does with the other models of a page, in a sentence, where it has a use for them. They're in place.others then, up to twelve, each with its name and the
                        corners of it, low and high. None of them is seen until the place puts one somewhere, with place.copy_of()

And build(place), which puts it there. place.py says where the model and the cameras are and how to stay out of their way, nodes.py how materials and movements are written, floor.py
how things lie about on a ground, moves.py how they move, air.py what light and sky are made of, and pieces/ holds the large figures.
    - Everything that moves runs in place.loop seconds, whatever that is, and is back where it began at the end of them.
    - Chance comes from place.dice alone, so the same command gives the same picture, and --seed another. place.luck are dice as well, which fall another way for every model, and for each
      always the same. What came of it can be said in place.note, a sentence that whoever asked gets to read.
    - Where it chooses the best of several, it does that with ties.py, or another processor would choose another.
    - What's hidden asks place.hides(name) first and says place.hid(name, where) when it's there.
    - Whatever one sees through, such as glass, mist and rain, is made with airy=True.
    - place.best is the second of the loop that makes the best picture.

For that it stands in every list, takes models of any size and pictures of any shape, comes in pages, pictures, films and .blend files, on a graphics card or without one, and goes into
the packed script. And it's checked without anybody writing a test, by itself with show.py --check NAME, round a thing in one hand, a person, a train, a plate and a pole:
    - It uses nothing that only one of Linux, a Mac and Windows has.
    - The best view cuts none of them off, in any shape of picture.
    - 85 of 100 lines from a camera reach the model, from its best side and from everywhere else it can be seen from: all round, or within its arc. Where the model is carried, in the best moment.
    - A grey ball in its place comes out neither black nor white.
    - The ground isn't more than 3 % of its size away from its feet, and in a row of several no one's feet are buried. That's not asked where it's carried.
    - The picture after the last is the first again, and the same seed gives the same place. If nothing in it moves, that's said and no fault.
    - Everything hidden is there when it's wanted, and nothing of it when it isn't.
    - Where it says that it does something with other models, something is different with them there, and they stay as they were.
    - All of it says it's part of the stage, and all of it goes away again, also when building breaks off.
"""
