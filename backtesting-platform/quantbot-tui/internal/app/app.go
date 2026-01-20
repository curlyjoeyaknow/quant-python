package app

import (
	"github.com/backtesting-platform/quantbot-tui/internal/menu"
)

// Run starts the TUI application
func Run() error {
	m := menu.New()
	return m.Run()
}
