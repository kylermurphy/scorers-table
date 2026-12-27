# frozen_string_literal: true

# Makes Liquid's `assign` tag cheap (docs/stage-6-spec.md, section 2). This is the site's one plugin.
#
# Liquid 4 adds up an "assign score" for every `{% assign %}` by walking the whole value: every list, key and
# string. `stats` (a whole season) is assigned twice on every page, so the build time grew with the square of the
# league (30 teams: over 4 minutes). The score only matters when a site sets an assign limit, and Jekyll sets
# none, so counting every value as 1 changes no output.
#
# It patches a private method of Liquid, so it is guarded: the build stops with a message naming this file when
#   * the Liquid in Gemfile.lock is not version 4, or
#   * Liquid 4 has no private Assign#assign_score_of,
# so a Gemfile update can never silently undo it (or patch a method that now means something else).
# tests/test_liquid_patch.py checks all three cases.

require "liquid"

module ScorersTable
  module CheapAssignScore
    private

    def assign_score_of(_value)
      1
    end
  end

  # True when the patch is in place. The arguments are for the tests.
  def self.patch_liquid_assign(version = Liquid::VERSION, tag = Liquid::Assign)
    unless version.start_with?("4.")
      raise "_plugins/liquid_assign_score.rb: written for Liquid 4, but this build uses Liquid #{version}. " \
            "Read how this Liquid scores `assign` (lib/liquid/tags/assign.rb): if it still walks the whole value " \
            "in a private Assign#assign_score_of, allow #{version.split('.').first}.x in this file's version check; " \
            "if not, delete the plugin. See docs/stage-6-spec.md, section 2."
    end
    unless tag.private_method_defined?(:assign_score_of)
      raise "_plugins/liquid_assign_score.rb: Liquid #{version} has no private Assign#assign_score_of to patch. " \
            "Read how this Liquid scores `assign` (lib/liquid/tags/assign.rb), then update the plugin or delete it. " \
            "See docs/stage-6-spec.md, section 2."
    end

    tag.prepend(CheapAssignScore)
    true
  end
end

ScorersTable.patch_liquid_assign
