def main():
    dist, exe_suffix, planned = sys.argv[1:]
    outputs = [
        (name + exe_suffix, source)
        for component, package, binaries in json.loads(planned)
        for name, source in cargo_artifacts(component, package, binaries)
    ]
    for filename, source in outputs:
        if source.name != filename:
            raise StageError("Cargo reported {!r}, not the expected native {!r}; check the configured target".format(source.name, filename))
    # Resolve every expected executable before touching the staged directory.
    destination = Path(dist)
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".cargo-stage-", dir=destination) as scratch:
        staging = Path(scratch)
        for filename, source in outputs:
            shutil.copy(source, staging / filename)
        for filename, _source in outputs:
            (staging / filename).replace(destination / filename)


if __name__ == "__main__":
    try:
        main()
    except (StageError, OSError) as error:
        print("error: {}".format(error), file=sys.stderr)
        sys.exit(1)
