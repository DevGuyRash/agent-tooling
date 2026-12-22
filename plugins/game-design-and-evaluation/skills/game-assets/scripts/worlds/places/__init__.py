"""The places themselves, one file for each. To add one, put a file here. Nothing else has to know of it.

Its ABOUT, plain values that are read without running the file:
    title, says         its name for people, and the place in a sentence
    light, shows, words what lights the model, what that is good for testing, and the words people may look for it by
    sizes               how large a model may be in metres, from and to. Beside a larger one the whole place is drawn larger
    view                its best side: from how many degrees round and up, through what lens, how much of the picture the model fills, how far the picture is slid left and low, and how
                        far the lens is stopped down where what's far off has to be sharp, 2 unless it says so
    seconds             how long its own loop takes, from 12 to 30
    costs               memory on the graphics card in GB, and seconds to build it and to draw a picture
    dusty               True where dust hangs in its air in many layers, for whoever draws it
    hides               what can be hidden in it: a name and what it is, for each
    also                other lights it comes in, by the end of their names, each with whatever differs from the above. place.light says which one is wanted
    pack                what it can use out of an extra pack, as pack.find() names it

And build(place), which puts it there. place.py says where the model and the cameras are and how to stay out of their way, nodes.py how materials and movements are written, floor.py
how things lie about on a ground, moves.py how they move, air.py what light and sky are made of, and pieces/ holds the large figures. Everything that moves runs in place.loop
seconds, whatever that is, and what's hidden asks place.hides(name) first and says place.hid(name, where) when it's there.
"""
