PYTHON ?= python3
PREFIX ?= $(HOME)/.local
BINDIR ?= $(PREFIX)/bin

.PHONY: test check demo install uninstall clean

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) -m compileall -q skyfish

demo:
	$(PYTHON) scripts/demo.py

install:
	install -d "$(BINDIR)"
	ln -sf "$(CURDIR)/skyfish-cli" "$(BINDIR)/skyfish"
	@echo "installed $(BINDIR)/skyfish -> $(CURDIR)/skyfish-cli"
	@case ":$$PATH:" in *":$(BINDIR):"*) echo "PATH ok";; \
	 *) echo "add to PATH: export PATH=\"$(BINDIR):$$PATH\"";; esac

uninstall:
	rm -f "$(BINDIR)/skyfish"
	@echo "removed $(BINDIR)/skyfish"

clean:
	rm -rf __pycache__ skyfish/__pycache__ tests/__pycache__ skyfish.db skyfish.db-wal skyfish.db-shm
